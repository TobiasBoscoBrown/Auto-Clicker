import os
import shutil
from pathlib import Path

# Create distribution template
dist_template = Path('dist_template')
screenshots_dir = dist_template / 'screenshots'

# Remove existing template if it exists
if dist_template.exists():
    shutil.rmtree(dist_template)

# Create fresh template structure
os.makedirs(screenshots_dir, exist_ok=True)

# Create a README in the screenshots folder
with open(screenshots_dir / 'README.txt', 'w') as f:
    f.write("""Add your screenshot images here!

Instructions:
1. Take screenshots of the buttons/UI elements you want to click
2. Save them as PNG files in this folder
3. The auto-clicker will automatically detect and click these elements

Tips:
- Make sure screenshots are clear and exact
- Use PNG format only
- Avoid including unnecessary background
- Test with the program running to verify detection
""")
