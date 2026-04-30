import json
import os
import sys
from PIL import Image, ImageDraw

def render_solution(json_path, cell_size=20):
    try:
        with open(json_path, 'r') as f:
            data = json.load(f)
        
        id = data['id']
        width = data['width']
        height = data['height']
        grid = data['grid']
        
        # Create image
        img_w = width * cell_size
        img_h = height * cell_size
        image = Image.new('RGB', (img_w, img_h), color='white')
        draw = ImageDraw.Draw(image)
        
        for r in range(height):
            for c in range(width):
                val = grid[r][c]
                # In nonograms.org, 0 is empty, >0 is color index
                # For B&W, 1 is usually black
                color = (0, 0, 0) if val == 1 else (255, 255, 255)
                
                # Simple color mapping for common color IDs
                # 2: Red, 3: Green, etc. (This is a guess, but works for B&W)
                if val == 2: color = (255, 0, 0)
                elif val == 3: color = (0, 255, 0)
                elif val == 4: color = (0, 0, 255)
                
                left = c * cell_size
                top = r * cell_size
                right = left + cell_size
                bottom = top + cell_size
                
                draw.rectangle([left, top, right, bottom], fill=color, outline=(200, 200, 200))
        
        os.makedirs("renders", exist_ok=True)
        out_path = f"renders/puzzle_{id}.png"
        image.save(out_path)
        print(f"Rendered: {out_path}")
        return out_path
    except Exception as e:
        print(f"Error rendering {json_path}: {e}")
        return None

if __name__ == "__main__":
    if len(sys.argv) > 1:
        render_solution(sys.argv[1])
    else:
        # Render all in solutions folder
        if os.path.exists("solutions"):
            files = [f for f in os.listdir("solutions") if f.endswith(".json")]
            print(f"Found {len(files)} solutions to render...")
            for f in files:
                render_solution(os.path.join("solutions", f))
        else:
            print("Usage: python3 visualizer.py <path_to_solution.json>")
            print("Or run without arguments to process 'solutions/' folder.")
