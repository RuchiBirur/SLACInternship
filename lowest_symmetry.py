from dictionary_function import sorting_function

parsed_dict = sorting_function('C:/Users/bbiru/Downloads/space_groups.txt')
#print("Clean Dictionary:", parsed_dict)

# Initialize a list to store the possible space groups for top rankings
top_rankings = []

# Read the shortened_log.txt file
file_path = "C:/Users/bbiru/Downloads/mosflm.lp"
with open(file_path, 'r') as file:
    lines = file.readlines()


start_line = None
for i, line in enumerate(lines):
    if line.strip().startswith("No PENALTY LATT"):
        start_line = i + 1
        break

# only the first line for each entry is processed
if start_line is not None:
    for line in lines[start_line:]:
        if line.strip() == "":
            continue
        parts = line.split()
        if len(parts) >= 10 and parts[0].isdigit():  # Ensure the line starts with a number
            # Split the line into columns
            no = int(parts[0])
            penalty = int(parts[1])

            possible_spacegroups = ' '.join(parts[9:])
            if penalty <= 20 and no > 3: #skipping the P1 groups and anything over a penalty score of 20
                top_rankings.append(possible_spacegroups)


first_symmetry = [s.split(',')[0].strip() for s in top_rankings]

print("The top 10 space group rankings are:", first_symmetry)

#create a new dict to compare with matching keys and valus in clean_dict
new_dictionary = {}
for c in first_symmetry:
    if c in parsed_dict:
        new_dictionary[c] = parsed_dict[c]

# Print the new dictionary
print("New Dictionary:", new_dictionary)

# Function to find the key with the minimum value in a dictionary
def key_of_min(d):
    return min(d, key=d.get)

# Find the lowest space group symmetry
if new_dictionary:
    lowest_spacegroup = key_of_min(new_dictionary)
    print("Lowest space group symmetry:", lowest_spacegroup)
else:
    print("New Dictionary is empty. No matches found.")