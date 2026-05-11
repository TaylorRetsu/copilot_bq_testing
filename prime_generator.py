"""
Prime Number Generator using Multiprocessing

This module generates the first 10,000 prime numbers efficiently using 
multiple CPU processes. It includes timing, exception handling, and 
comprehensive documentation.
"""

import multiprocessing
from typing import List, Tuple
import time
import sys


def is_prime(n: int) -> bool:
    """
    Determine if a number is prime using an optimized trial division method.
    
    Args:
        n: The number to check for primality.
        
    Returns:
        bool: True if n is prime, False otherwise.
        
    Raises:
        TypeError: If n is not an integer.
    """
    try:
        # Handle edge cases
        if not isinstance(n, int):
            raise TypeError(f"Expected integer, got {type(n).__name__}")
        
        if n <= 1:
            return False
        if n <= 3:
            return True
        if n % 2 == 0 or n % 3 == 0:
            return False
        
        # Check divisibility up to sqrt(n)
        # Use 6k ± 1 optimization: all primes > 3 are of the form 6k ± 1
        i = 5
        while i * i <= n:
            if n % i == 0 or n % (i + 2) == 0:
                return False
            i += 6
        
        return True
    except TypeError as e:
        print(f"Error in is_prime: {e}")
        raise


def find_primes_in_range(start: int, end: int) -> List[int]:
    """
    Find all prime numbers within a given range.
    
    This function is designed to be run in a separate process and checks
    each number in the range for primality.
    
    Args:
        start: The starting number (inclusive) of the range.
        end: The ending number (exclusive) of the range.
        
    Returns:
        List[int]: A list of all prime numbers found in the range.
        
    Raises:
        ValueError: If start >= end or either is negative.
    """
    try:
        # Validate input parameters
        if start < 0 or end < 0:
            raise ValueError("Range boundaries must be non-negative")
        if start >= end:
            raise ValueError("Start must be less than end")
        
        # Initialize empty list to store primes
        primes = []
        
        # Check each number in the range
        for num in range(start, end):
            if is_prime(num):
                primes.append(num)
        
        return primes
    except (ValueError, TypeError) as e:
        print(f"Error in find_primes_in_range: {e}")
        return []


def generate_primes_multiprocessing(target_count: int = 10000) -> Tuple[List[int], float]:
    """
    Generate prime numbers using multiprocessing for efficiency.
    
    This function divides the search range across multiple CPU cores
    to speed up prime detection. The 10,000th prime is 104,729, so
    we search up to a reasonable upper bound.
    
    Args:
        target_count: The number of primes to generate (default: 10,000).
        
    Returns:
        Tuple[List[int], float]: A tuple containing:
            - List of prime numbers found
            - Execution time in seconds
            
    Raises:
        ValueError: If target_count is not positive.
    """
    try:
        if target_count <= 0:
            raise ValueError("target_count must be positive")
        
        # Record start time for performance measurement
        start_time = time.time()
        
        # Estimate upper bound: approximate location of nth prime
        # Using the approximation: nth prime ≈ n * ln(n) for large n
        # Calculate upper bound estimate for where to search up to
        # Using the approximation: nth prime ≈ n * ln(n) for large n
        import math
        if target_count < 10:
            upper_bound = 30
        else:
            # Overestimate upper bound to ensure we find enough primes
            upper_bound = int(target_count * (math.log(target_count) + math.log(math.log(target_count)))) + 100
        
        # Get the number of available CPU cores for parallel processing
        num_processes = multiprocessing.cpu_count()
        print(f"Using {num_processes} CPU cores for multiprocessing")
        print(f"Searching for primes up to approximately {upper_bound:,}")
        print()
        
        # Divide the search range into chunks for each process
        chunk_size = upper_bound // num_processes
        
        # Create a process pool for efficient parallel processing
        with multiprocessing.Pool(processes=num_processes) as pool:
            # Create ranges for each process
            ranges = []
            for i in range(num_processes):
                range_start = i * chunk_size + 2  # Start from 2 (first prime)
                if i == num_processes - 1:
                    # Last process gets the remainder
                    range_end = upper_bound
                else:
                    range_end = (i + 1) * chunk_size
                
                ranges.append((range_start, range_end))
            
            # Distribute work across processes and collect results
            print("Processing ranges in parallel...")
            results = pool.starmap(find_primes_in_range, ranges)
        
        # Combine and sort all primes from all processes
        all_primes = []
        for result in results:
            all_primes.extend(result)
        
        # Remove duplicates and sort
        all_primes = sorted(set(all_primes))
        
        # Calculate execution time
        execution_time = time.time() - start_time
        
        return all_primes, execution_time
        
    except (ValueError, AttributeError) as e:
        print(f"Error in generate_primes_multiprocessing: {e}")
        return [], 0.0


def print_results(primes: List[int], execution_time: float, target_count: int = 10000) -> None:
    """
    Print formatted results of the prime generation process.
    
    Args:
        primes: List of generated prime numbers.
        execution_time: Time taken to generate the primes.
        target_count: The target count of primes to generate.
        
    Raises:
        TypeError: If inputs are of incorrect type.
    """
    try:
        if not isinstance(primes, list):
            raise TypeError("primes must be a list")
        if not isinstance(execution_time, (int, float)):
            raise TypeError("execution_time must be a number")
        
        print("=" * 70)
        print("PRIME NUMBER GENERATION RESULTS")
        print("=" * 70)
        print(f"Target count: {target_count:,}")
        print(f"Primes found: {len(primes):,}")
        print(f"Execution time: {execution_time:.4f} seconds")
        
        if len(primes) > 0:
            print(f"First 20 primes: {primes[:20]}")
            print(f"Last 20 primes: {primes[-20:]}")
            print()
            print(f"Smallest prime: {primes[0]}")
            print(f"Largest prime: {primes[-1]}")
        
        if len(primes) >= target_count:
            print(f"\n✓ Successfully generated {target_count:,} primes!")
            print(f"The {target_count:,}th prime is: {primes[target_count-1]:,}")
        else:
            print(f"\nWarning: Only found {len(primes):,} primes (target was {target_count:,})")
        
        print("=" * 70)
        
    except TypeError as e:
        print(f"Error in print_results: {e}")


def save_primes_to_file(primes: List[int], filename: str = "primes_10000.txt") -> None:
    """
    Save the generated prime numbers to a file.
    
    Args:
        primes: List of prime numbers to save.
        filename: Name of the output file (default: primes_10000.txt).
        
    Raises:
        IOError: If there's an error writing to the file.
        TypeError: If primes is not a list.
    """
    try:
        if not isinstance(primes, list):
            raise TypeError("primes must be a list")
        
        with open(filename, 'w') as f:
            # Write header
            f.write(f"First {len(primes)} Prime Numbers\n")
            f.write(f"Generated using multiprocessing\n")
            f.write("=" * 50 + "\n\n")
            
            # Write primes, 10 per line for readability
            for i, prime in enumerate(primes, 1):
                f.write(f"{prime:>8}")
                if i % 10 == 0:
                    f.write("\n")
                else:
                    f.write(" ")
            
            # Ensure file ends with newline
            if len(primes) % 10 != 0:
                f.write("\n")
        
        print(f"Saved {len(primes):,} primes to {filename}")
    except IOError as e:
        print(f"Error saving to file: {e}")
    except TypeError as e:
        print(f"Type error in save_primes_to_file: {e}")


def main() -> None:
    """
    Main entry point for the prime number generator.
    
    Orchestrates the generation of the first 10,000 prime numbers
    using multiprocessing, displays results, and optionally saves
    to a file.
    """
    try:
        print("Starting Prime Number Generator (Multiprocessing)")
        print("Target: First 10,000 prime numbers")
        print()
        
        # Generate primes using multiprocessing
        primes, execution_time = generate_primes_multiprocessing(target_count=10000)
        
        # Print formatted results
        print_results(primes, execution_time, target_count=10000)
        
        # Save results to file
        if primes:
            save_primes_to_file(primes)
        
        # Display performance metrics
        if execution_time > 0:
            print(f"\nPerformance: {len(primes) / execution_time:.0f} primes checked per second")
        
    except Exception as e:
        print(f"Unexpected error in main: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    # Ensure multiprocessing works correctly on Windows
    multiprocessing.freeze_support()
    main()
