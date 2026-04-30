use num_bigint::BigUint;
use num_traits::{One, Zero};

fn solve_line_bit(hints: &[usize], filled: BigUint, empty: BigUint, n: usize) -> Option<(BigUint, BigUint)> {
    let num_hints = hints.len();
    if num_hints == 0 {
        if !filled.is_zero() { return None; }
        let all_empty = (BigUint::one() << n) - BigUint::one();
        return Some((BigUint::zero(), all_empty));
    }

    let mut dp_f = vec![vec![false; num_hints + 1]; n + 1];
    let mut dp_b = vec![vec![false; num_hints + 1]; n + 2];

    dp_f[0][0] = true;
    for i in 0..=n {
        for j in 0..=num_hints {
            if !dp_f[i][j] { continue; }
            if i < n && !filled.get_bit(i as u64) {
                dp_f[i + 1][j] = true;
            }
            if j < num_hints {
                let len = hints[j];
                if i + len <= n {
                    let block_mask = ((BigUint::one() << len) - BigUint::one()) << i;
                    if (empty.clone() & &block_mask).is_zero() {
                        if j < num_hints - 1 {
                            if i + len + 1 <= n && !filled.get_bit((i + len) as u64) {
                                dp_f[i + len + 1][j + 1] = true;
                            }
                        } else {
                            dp_f[i + len][j + 1] = true;
                        }
                    }
                }
            }
        }
    }

    dp_b[n + 1][num_hints] = true;
    for i in (1..=n + 1).rev() {
        for j in (0..=num_hints).rev() {
            if !dp_b[i][j] { continue; }
            if i > 1 && !filled.get_bit((i - 2) as u64) {
                dp_b[i - 1][j] = true;
            }
            if j > 0 {
                let len = hints[j - 1];
                if i > len {
                    let start = i - 1 - len;
                    let block_mask = ((BigUint::one() << len) - BigUint::one()) << start;
                    if (empty.clone() & &block_mask).is_zero() {
                        if j > 1 {
                            if i > len + 1 && !filled.get_bit((i - len - 2) as u64) {
                                dp_b[i - len - 1][j - 1] = true;
                            }
                        } else {
                            dp_b[i - len][j - 1] = true;
                        }
                    }
                }
            }
        }
    }

    if !dp_f[n][num_hints] { return None; }

    let mut possible_filled = BigUint::zero();
    let mut possible_empty = BigUint::zero();

    for j in 0..num_hints {
        let len = hints[j];
        for i in 0..=n - len {
            let left_ok = if j == 0 {
                let prefix_mask = (BigUint::one() << i) - BigUint::one();
                (filled.clone() & prefix_mask).is_zero()
            } else {
                i > 0 && !filled.get_bit((i - 1) as u64) && dp_f[i - 1][j]
            };

            let right_ok = if j == num_hints - 1 {
                let suffix_mask = ((BigUint::one() << (n - (i + len))) - BigUint::one()) << (i + len);
                (filled.clone() & suffix_mask).is_zero()
            } else {
                i + len < n && !filled.get_bit((i + len) as u64) && dp_b[i + len + 2][j + 1]
            };

            if left_ok && right_ok {
                let block_mask = ((BigUint::one() << len) - BigUint::one()) << i;
                if (empty.clone() & &block_mask).is_zero() {
                    possible_filled |= block_mask;
                }
            }
        }
    }

    for i in 0..n {
        for j in 0..=num_hints {
            if dp_f[i][j] && (if i + 2 <= n + 1 { dp_b[i + 2][j] } else { j == num_hints }) {
                possible_empty.set_bit(i as u64, true);
                break;
            }
        }
    }

    for i in 0..n {
        let f = possible_filled.get_bit(i as u64);
        let e = possible_empty.get_bit(i as u64);
        if !f && !e {
            println!("Collision at index {}", i);
            return None;
        }
    }

    Some((possible_filled, possible_empty))
}

fn main() {
    let res = solve_line_bit(&[2, 8], BigUint::zero(), BigUint::zero(), 11);
    match res {
        Some((f, e)) => println!("Result: f={:b}, e={:b}", f, e),
        None => println!("None"),
    }
}
