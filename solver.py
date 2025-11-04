import time
import hashlib
import itertools
import string
import time
from Pyro4 import expose


CHAR_SET = string.ascii_lowercase 
MIN_LEN = 1
MAX_LEN = 5

def calculate_keyspace_size(char_set, min_len, max_len):
    """Calculates the total number of possible keys."""
    total_size = 0
    num_chars = len(char_set)
    for length in range(min_len, max_len + 1):
        total_size += (num_chars ** length)
    return total_size


SECRET_KEY_TO_CRACK = "hhtfd" 
TARGET_HASH = hashlib.sha256(SECRET_KEY_TO_CRACK.encode('utf-8')).hexdigest()

class Solver:
    """
    The client class that manages the distributed brute-force task.
    """
    def __init__(self, workers=None, input_file_name=None, output_file_name=None):
        self.workers = workers or []
        self.target_hash = TARGET_HASH
        self.output_file_name = output_file_name
        
        if not self.workers:
             print("WARNING: No workers provided. Execution will not be parallelized.")
             
        self.total_keyspace = calculate_keyspace_size(CHAR_SET, MIN_LEN, MAX_LEN)
        
        print("Initialized Parallel Brute Force Solver")
        
    @staticmethod
    @expose
    def crack_range(target_hash, start_index, end_index, char_set, min_len, max_len):

        def key_generator(char_set, min_len, max_len):
            for length in range(min_len, max_len + 1):
                for combination in itertools.product(char_set, repeat=length):
                    yield "".join(combination)

        key_iterator = key_generator(char_set, min_len, max_len)
        
        key_count = 0
        
        for _ in range(start_index):
            try:
                next(key_iterator)
            except StopIteration:
                return None
        
        for key in key_iterator:
            if key_count >= (end_index - start_index):
                break
            
            key_bytes = key.encode('utf-8')
            current_hash = hashlib.sha256(key_bytes).hexdigest()
            
            if current_hash == target_hash:
                return (key, target_hash)
                
            key_count += 1
                
        return None


    def solve(self):
        print("\n--- Parallel Hash Cracking Started ---")
        
        if not self.workers:
            print("Cannot run in parallel without workers. Exiting.")
            return

        start_time = time.time()
        
        found_key = self.parallel_crack()
        
        end_time = time.time()
        execution_time = end_time - start_time
                    
        self.write_output(execution_time, found_key)

    def parallel_crack(self):
        num_workers = len(self.workers)
        keys_per_worker = self.total_keyspace // num_workers
        remainder = self.total_keyspace % num_workers
        
        futures = []
        current_start_index = 0
        

        for i in range(num_workers):
            worker_range_size = keys_per_worker + (1 if i < remainder else 0)
            current_end_index = current_start_index + worker_range_size
            
            future = self.workers[i].crack_range(
                self.target_hash, 
                current_start_index, 
                current_end_index,
                CHAR_SET,
                MIN_LEN,
                MAX_LEN
            )
            futures.append(future)
            current_start_index = current_end_index

        results = []
        for future in futures:
            try:
                result = future.value
                results.append(result)
                
            except Pyro4.errors.ConnectionClosedError as e:
                print("Connection error while retrieving result: ")                
            except Exception as e:
                print("An unexpected error occurred retrieving result: ")

        for result in results:
            if result:
                return result

        return None

    def write_output(self, execution_time, found_key):

        filename = self.output_file_name
        try:
            with open(filename, 'w') as f:
                f.write('Target Hash: {}\n'.format(self.target_hash))
                f.write('Search Space: {:,} potential keys (Max length {})\n'.format(self.total_keyspace, MAX_LEN))
                if found_key:
                     f.write('Found Key: {}\n'.format(found_key[0]))
                else:
                     f.write('Key was NOT found in the tested range.\n')
                f.write('Execution Time: {:.4f} seconds\n'.format(execution_time))
            print("Results written to {}.".format(filename))
        except IOError as e:
            print("Error writing output file: {}".format(e))