use std::fs;

#[derive(Debug, serde::Deserialize, Clone)]
struct Hint {
    length: usize,
    color: usize,
}

#[derive(Debug, serde::Deserialize)]
struct Clues {
    rows: Vec<Vec<Hint>>,
    cols: Vec<Vec<Hint>>,
    width: usize,
    height: usize,
}

fn solve_line(line: &[i8], hints: &[Hint]) -> Option<Vec<i8>> {
    let n = line.len();
    let m = hints.len();
    
    let mut dp_f = vec![vec![false; m + 1]; n + 1];
    dp_f[0][0] = true;
    for i in 0..=n {
        for j in 0..=m {
            if !dp_f[i][j] { continue; }
            if i < n && line[i] <= 0 { dp_f[i+1][j] = true; }
            if j < m {
                let h = &hints[j];
                let end = i + h.length;
                if end <= n {
                    let mut ok = true;
                    for k in i..end { if line[k] != -1 && line[k] != h.color as i8 { ok = false; break; } }
                    if ok {
                        if end < n {
                            if j + 1 < m && hints[j+1].color == h.color {
                                if line[end] <= 0 { dp_f[end+1][j+1] = true; }
                            } else {
                                dp_f[end][j+1] = true;
                            }
                        } else if end == n && j + 1 == m {
                            dp_f[n][m] = true;
                        }
                    }
                }
            }
        }
    }

    if !dp_f[n][m] {
        println!("dp_f[n][m] is false! line len: {}, hints: {:?}", n, hints);
        return None; 
    }
    Some(vec![])
}

fn main() {
    let content = fs::read_to_string("test_clues.json").unwrap();
    let clues: Clues = serde_json::from_str(&content).unwrap();
    
    println!("Checking rows...");
    for (r, row_hints) in clues.rows.iter().enumerate() {
        let line = vec![-1; clues.width];
        if solve_line(&line, row_hints).is_none() {
            println!("Failed on row {}", r);
        }
    }
    
    println!("Checking cols...");
    for (c, col_hints) in clues.cols.iter().enumerate() {
        let line = vec![-1; clues.height];
        if solve_line(&line, col_hints).is_none() {
            println!("Failed on col {}", c);
        }
    }
}
