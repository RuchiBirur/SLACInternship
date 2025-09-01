def find_lowest_spacegroup(modified_dict, first_symmetry):
    new_dictionary = {}
    for key, value in modified_dict.items():
        if value in first_symmetry:
            new_dictionary[value] = key

    def key_of_min(d):
        return min(d, key=d.get)

    # Find the lowest space group symmetry
    if new_dictionary:
        lowest_spacegroup = key_of_min(new_dictionary)
        print("Lowest space group symmetry:", lowest_spacegroup)
    else:
        print("New Dictionary is empty. No matches found.")
    print(new_dictionary)