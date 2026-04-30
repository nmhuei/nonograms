use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::io::{self, BufRead};
use std::sync::Mutex;
use num_bigint::BigUint;
use num_traits::{One, Zero};
use rayon::prelude::*;

#[derive(Debug, Serialize, Deserialize)]
struct Puzzle {
    id: String,
    width: usize,
    height: usize,
    rows: Vec<Vec<usize>>,
    cols: Vec<Vec<usize>>,
}

struct Solver {
    width: usize,
    height: usize,
    rows: Vec<Vec<usize>>,
    cols: Vec<Vec<usize>>,
    rows_filled: Vec<BigUint>,
    rows_empty: Vec<BigUint>,
    cols_filled: Vec<BigUint>,
    cols_empty: Vec<BigUint>,
    cache: Mutex<HashMap<(Vec<usize>, BigUint, BigUint, usize), Option<(BigUint, BigUint)>>>,
}

impl Solver {
    fn new(puzzle: Puzzle) -> Self {
        Self {
            width: puzzle.width,
            height: puzzle.height,
            rows: puzzle.rows,
            cols: puzzle.cols,
            rows_filled: vec![BigUint::zero(); puzzle.height],
            rows_empty: vec![BigUint::zero(); puzzle.height],
            cols_filled: vec![BigUint::zero(); puzzle.width],
            cols_empty: vec![BigUint::zero(); puzzle.width],
            cache: Mutex::new(HashMap::new()),
        }
    }

    fn has_bit(val: &BigUint, bit: usize) -> bool {
        !((val >> bit) & BigUint::one()).is_zero()
    }

    fn set_cell(&mut self, r: usize, c: usize, val: i8) {
        if val == 1 {
            self.rows_filled[r].set_bit(c as u64, true);
            self.cols_filled[c].set_bit(r as u64, true);
        } else if val == -1 {
            self.rows_empty[r].set_bit(c as u64, true);
            self.cols_empty[c].set_bit(r as u64, true);
        }
    }

    fn solve_line_bit(&self, hints: &[usize], filled: BigUint, empty: BigUint, n: usize) -> Option<(BigUint, BigUint)> {
        let key = (hints.to_vec(), filled.clone(), empty.clone(), n);
        {
            let cache = self.cache.lock().unwrap();
            if let Some(res) = cache.get(&key) {
                return res.clone();
            }
        }

        let num_hints = hints.len();
        let mut dp = vec![vec![false; num_hints + 1]; n + 1];
        dp[0][0] = true;

        for i in 1..=n {
            for j in 0..=num_hints {
                // Case 1: Cell i-1 is a gap
                if !Self::has_bit(&filled, i - 1) && dp[i-1][j] {
                    dp[i][j] = true;
                }
                // Case 2: Hint j-1 ends at i
                if j > 0 {
                    let len = hints[j-1];
                    if i >= len {
                        let start = i - len;
                        let block_mask = ((BigUint::one() << len) - BigUint::one()) << start;
                        if (empty.clone() & &block_mask).is_zero() {
                            if j == 1 {
                                if dp[start][0] { dp[i][j] = true; }
                            } else if start > 0 && !Self::has_bit(&filled, start - 1) && dp[start-1][j-1] {
                                dp[i][j] = true;
                            }
                        }
                    }
                }
            }
        }

        if !dp[n][num_hints] { return None; }

        let mut dp_b = vec![vec![false; num_hints + 1]; n + 1];
        dp_b[n][num_hints] = true;
        for i in (0..n).rev() {
            for j in (0..=num_hints).rev() {
                // Case 1: Cell i is a gap
                if !Self::has_bit(&filled, i) && dp_b[i+1][j] {
                    dp_b[i][j] = true;
                }
                // Case 2: Hint j starts at i
                if j < num_hints {
                    let len = hints[j];
                    if i + len <= n {
                        let end = i + len;
                        let block_mask = ((BigUint::one() << len) - BigUint::one()) << i;
                        if (empty.clone() & &block_mask).is_zero() {
                            if j == num_hints - 1 {
                                if dp_b[end][num_hints] { dp_b[i][j] = true; }
                            } else if end < n && !Self::has_bit(&filled, end) && dp_b[end+1][j+1] {
                                dp_b[i][j] = true;
                            }
                        }
                    }
                }
            }
        }

        let mut can_be_filled = BigUint::zero();
        let mut can_be_empty = BigUint::zero();

        for i in 0..n {
            // Check if cell i can be empty
            for j in 0..=num_hints {
                if dp[i][j] && !Self::has_bit(&filled, i) && dp_b[i+1][j] {
                    can_be_empty.set_bit(i as u64, true);
                    break;
                }
            }
            // Check if cell i can be filled
            for j in 0..num_hints {
                let len = hints[j];
                for start in (i.saturating_sub(len - 1))..=(i.min(n - len)) {
                    let end = start + len;
                    let left_ok = if j == 0 {
                        dp[start][0]
                    } else {
                        start > 0 && !Self::has_bit(&filled, start - 1) && dp[start-1][j]
                    };
                    if left_ok {
                        let block_mask = ((BigUint::one() << len) - BigUint::one()) << start;
                        if (empty.clone() & &block_mask).is_zero() {
                            let right_ok = if j == num_hints - 1 {
                                dp_b[end][num_hints]
                            } else {
                                end < n && !Self::has_bit(&filled, end) && dp_b[end + 1][j + 1]
                            };
                            if right_ok {
                                can_be_filled.set_bit(i as u64, true);
                                break;
                            }
                        }
                    }
                }
                if Self::has_bit(&can_be_filled, i) { break; }
            }
        }

        let all_bits = (BigUint::one() << n) - BigUint::one();
        let mandatory_filled = all_bits.clone() ^ &can_be_empty;
        let mandatory_empty = all_bits ^ &can_be_filled;

        let res = Some((mandatory_filled, mandatory_empty));
        let mut cache = self.cache.lock().unwrap();
        cache.insert(key, res.clone());
        res
    }

    pub fn solve(&mut self) -> Result<Vec<Vec<i8>>, String> {
        let mut changed = true;
        while changed {
            changed = false;

            // Solve rows
            let row_results: Vec<_> = (0..self.height).into_par_iter().map(|r| {
                (r, self.solve_line_bit(&self.rows[r], self.rows_filled[r].clone(), self.rows_empty[r].clone(), self.width))
            }).collect();

            for (r, res) in row_results {
                if let Some((f, e)) = res {
                    for c in 0..self.width {
                        let is_filled = Self::has_bit(&f, c);
                        let is_empty = Self::has_bit(&e, c);
                        if is_filled && !Self::has_bit(&self.rows_filled[r], c) {
                            self.set_cell(r, c, 1);
                            changed = true;
                        } else if is_empty && !Self::has_bit(&self.rows_empty[r], c) {
                            self.set_cell(r, c, -1);
                            changed = true;
                        }
                    }
                } else {
                    return Err(format!("Logic collision in row {}", r));
                }
            }

            // Solve columns
            let col_results: Vec<_> = (0..self.width).into_par_iter().map(|c| {
                (c, self.solve_line_bit(&self.cols[c], self.cols_filled[c].clone(), self.cols_empty[c].clone(), self.height))
            }).collect();

            for (c, res) in col_results {
                if let Some((f, e)) = res {
                    for r in 0..self.height {
                        let is_filled = Self::has_bit(&f, r);
                        let is_empty = Self::has_bit(&e, r);
                        if is_filled && !Self::has_bit(&self.cols_filled[c], r) {
                            self.set_cell(r, c, 1);
                            changed = true;
                        } else if is_empty && !Self::has_bit(&self.cols_empty[c], r) {
                            self.set_cell(r, c, -1);
                            changed = true;
                        }
                    }
                } else {
                    return Err(format!("Logic collision in column {}", c));
                }
            }
        }

        if self.is_solved() {
            Ok(self.get_grid())
        } else {
            if let Some(final_grid) = self.backtrack() {
                Ok(final_grid)
            } else {
                Err("Could not solve with backtracking".to_string())
            }
        }
    }

    fn is_solved(&self) -> bool {
        let all_set = (BigUint::one() << self.width) - BigUint::one();
        for r in 0..self.height {
            let combined = &self.rows_filled[r] | &self.rows_empty[r];
            if combined != all_set { return false; }
        }
        true
    }

    fn get_grid(&self) -> Vec<Vec<i8>> {
        let mut grid = vec![vec![0; self.width]; self.height];
        for r in 0..self.height {
            for c in 0..self.width {
                if Self::has_bit(&self.rows_filled[r], c) { grid[r][c] = 1; }
                else if Self::has_bit(&self.rows_empty[r], c) { grid[r][c] = -1; }
            }
        }
        grid
    }

    fn backtrack(&mut self) -> Option<Vec<Vec<i8>>> {
        let (r, c) = self.pick_best_cell()?;
        let saved_rows_filled = self.rows_filled.clone();
        let saved_rows_empty = self.rows_empty.clone();
        let saved_cols_filled = self.cols_filled.clone();
        let saved_cols_empty = self.cols_empty.clone();

        for guess in [1, -1] {
            self.set_cell(r, c, guess);
            if let Ok(res) = self.solve() {
                return Some(res);
            }
            self.rows_filled = saved_rows_filled.clone();
            self.rows_empty = saved_rows_empty.clone();
            self.cols_filled = saved_cols_filled.clone();
            self.cols_empty = saved_cols_empty.clone();
        }
        None
    }

    fn pick_best_cell(&self) -> Option<(usize, usize)> {
        let mut best_cell = None;
        let mut max_score = -1.0;

        for r in 0..self.height {
            for c in 0..self.width {
                if !Self::has_bit(&self.rows_filled[r], c) && !Self::has_bit(&self.rows_empty[r], c) {
                    let score = self.calculate_cell_score(r, c);
                    if score > max_score {
                        max_score = score;
                        best_cell = Some((r, c));
                    }
                }
            }
        }
        best_cell
    }

    fn calculate_cell_score(&self, r: usize, c: usize) -> f64 {
        let row_hint_sum: usize = self.rows[r].iter().sum();
        let col_hint_sum: usize = self.cols[c].iter().sum();
        (row_hint_sum as f64 / self.width as f64) + (col_hint_sum as f64 / self.height as f64)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use num_bigint::BigUint;
    use num_traits::{One, Zero};

    #[test]
    fn test_bits() {
        let mut val = BigUint::zero();
        val.set_bit(3, true);
        val.set_bit(5, true);
        assert!(Solver::has_bit(&val, 3));
        assert!(Solver::has_bit(&val, 5));
        assert!(!Solver::has_bit(&val, 4));
        println!("Test bits passed! val: {:x}", val);
    }
}

fn main() {
    let stdin = io::stdin();
    for line in stdin.lock().lines() {
        let line = line.unwrap();
        if line.trim().is_empty() { continue; }
        let puzzle: Puzzle = match serde_json::from_str(&line) {
            Ok(p) => p,
            Err(e) => {
                println!("{}", serde_json::to_string(&serde_json::json!({"status": "error", "reason": e.to_string()})).unwrap());
                continue;
            }
        };

        let mut solver = Solver::new(puzzle);
        match solver.solve() {
            Ok(grid) => {
                println!("{}", serde_json::to_string(&serde_json::json!({"status": "success", "grid": grid})).unwrap());
            }
            Err(e) => {
                println!("{}", serde_json::to_string(&serde_json::json!({"status": "failed", "grid": null, "reason": e})).unwrap());
            }
        }
    }
}
