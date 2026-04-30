use num_bigint::BigUint;
use num_traits::{One, Zero};

fn has_bit(val: &BigUint, bit: usize) -> bool {
    let mask = BigUint::one() << bit;
    !(val & &mask).is_zero()
}

fn main() {
    let mut val = BigUint::zero();
    val |= BigUint::one() << 3;
    val |= BigUint::one() << 5;
    
    println!("val: {:x}", val);
    println!("has_bit(3): {}", has_bit(&val, 3));
    println!("has_bit(5): {}", has_bit(&val, 5));
    println!("has_bit(4): {}", has_bit(&val, 4));
}
