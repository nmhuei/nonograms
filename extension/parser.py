import re
import json

def parse_nonogram(html_file):
    with open(html_file, 'r') as f:
        content = f.read()

    # Dimensions
    size_match = re.search(r'Size: (\d+)x(\d+)', content)
    if size_match:
        width = int(size_match.group(1))
        height = int(size_match.group(2))
    else:
        # Fallback: find max indices
        height = 0
        while f'id="nmh0_{height}"' in content:
            height += 1
        width = 0
        while f'id="nmv{width}_0"' in content:
            width += 1

    print(f"Detected dimensions: {width}x{height}")

    # Rows (Horizontal clues)
    row_clues = []
    for r in range(height):
        row = []
        i = 0
        while True:
            # Pattern: <td id="nmh0_0" ...><div>1</div></td>
            pattern = rf'<td[^>]*id="nmh{i}_{r}"[^>]*><div>(\d+)</div></td>'
            match = re.search(pattern, content)
            if not match:
                break
            row.append(int(match.group(1)))
            i += 1
        row_clues.append(row)

    # Columns (Vertical clues)
    col_clues = []
    for c in range(width):
        col = []
        i = 0
        while True:
            # Pattern: <td id="nmv0_0" ...><div>1</div></td>
            pattern = rf'<td[^>]*id="nmv{c}_{i}"[^>]*><div>(\d+)</div></td>'
            match = re.search(pattern, content)
            if not match:
                break
            col.append(int(match.group(1)))
            i += 1
        col_clues.append(col)

    return {
        "width": width,
        "height": height,
        "rows": row_clues,
        "cols": col_clues
    }

if __name__ == "__main__":
    data = parse_nonogram('rendered.html')
    print(json.dumps(data, indent=2))
    with open('clues.json', 'w') as f:
        json.dump(data, f, indent=2)
