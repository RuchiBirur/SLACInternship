def sorting_function(filepath):
    with open(filepath, 'r') as file:
        content = file.readlines()

    # Create an empty dictionary
    file_dict = {}

    # Loop through each line in the content
    for line in content:
        # Skip lines that contain "SPGROUP" or "INTERNATIONAL"
        if 'SPGROUP' in line or 'INTERNATIONAL' in line:
            continue

        # Split the line into parts
        parts = line.split()

        key = parts[1].split('_')[0].strip()  # Take the content before the underscore as the key
        value = int(parts[0])

        if key not in file_dict:
            file_dict[key] = value

    return file_dict