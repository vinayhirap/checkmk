# ASLOPS Logo Generator for CheckMK Rebranding
# Run this from your checkmk-master folder
# Command: python generate_logos.py

import os
import shutil
import sys
import struct
import zlib

# ─────────────────────────────────────────────
# STEP 1: Install Pillow if not present
# ─────────────────────────────────────────────
try:
    from PIL import Image
    print("[OK] Pillow is already installed.")
except ImportError:
    print("[...] Pillow not found. Installing...")
    os.system(f"{sys.executable} -m pip install Pillow")
    from PIL import Image
    print("[OK] Pillow installed successfully.")


# ─────────────────────────────────────────────
# CONFIG — adjust if your folder is different
# ─────────────────────────────────────────────
SOURCE_PNG = "logo_aslops.png"   # your source logo (in same folder as this script)

BASE = os.path.join("checkmk-master", "web", "htdocs", "themes")
FACELIFT  = os.path.join(BASE, "facelift",    "images")
MODERN    = os.path.join(BASE, "modern-dark", "images")
ROOT_WEB  = os.path.join("checkmk-master", "web", "htdocs")

THEMES = [FACELIFT, MODERN]

# Sizes needed
SIZES = {
    "mk-logo.png":         (300, 60),    # login page wide logo
    "checkmk_icon.png":    (40,  40),    # navbar icon
    "logo_cmk_small.png":  (64,  64),    # sidebar small logo
    "favicon-16x16.png":   (16,  16),    # browser tab small
    "favicon-32x32.png":   (32,  32),    # browser tab normal
}

# ─────────────────────────────────────────────
# STEP 2: Check source file exists
# ─────────────────────────────────────────────
if not os.path.exists(SOURCE_PNG):
    print(f"\n[ERROR] '{SOURCE_PNG}' not found in current directory!")
    print(f"  Make sure you run this script from: C:\\Users\\vinay.hirap\\Downloads\\checkmk-master\\")
    print(f"  And that 'logo_aslops.png' is in that same folder.")
    sys.exit(1)

print(f"\n[OK] Found source logo: {SOURCE_PNG}")
src = Image.open(SOURCE_PNG).convert("RGBA")
print(f"     Original size: {src.width} x {src.height} px")

# ─────────────────────────────────────────────
# STEP 3: Generate all PNG sizes
# ─────────────────────────────────────────────
generated = {}

print("\n[...] Generating logo sizes...")
for filename, (w, h) in SIZES.items():
    resized = src.copy()
    resized.thumbnail((w, h), Image.LANCZOS)

    # Pad to exact size with transparent background
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    offset_x = (w - resized.width)  // 2
    offset_y = (h - resized.height) // 2
    canvas.paste(resized, (offset_x, offset_y), resized)

    out_path = filename
    canvas.save(out_path, "PNG")
    generated[filename] = out_path
    print(f"  [+] {filename} ({w}x{h})")

# ─────────────────────────────────────────────
# STEP 4: Generate favicon.ico (multi-size)
# ─────────────────────────────────────────────
print("\n[...] Generating favicon.ico ...")
ico_sizes = [(16,16), (32,32), (48,48)]
ico_images = []
for (w, h) in ico_sizes:
    img = src.copy()
    img.thumbnail((w, h), Image.LANCZOS)
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    canvas.paste(img, ((w - img.width)//2, (h - img.height)//2), img)
    ico_images.append(canvas)

ico_images[0].save(
    "favicon.ico",
    format="ICO",
    sizes=ico_sizes
)
print("  [+] favicon.ico (16x16, 32x32, 48x48)")

# ─────────────────────────────────────────────
# STEP 5: Copy to all theme directories
# ─────────────────────────────────────────────
print("\n[...] Copying files to CheckMK theme directories...")

errors = []

def safe_copy(src_file, dest_dir, dest_name):
    dest_path = os.path.join(dest_dir, dest_name)
    if not os.path.isdir(dest_dir):
        print(f"  [WARN] Directory not found, creating: {dest_dir}")
        os.makedirs(dest_dir, exist_ok=True)
    shutil.copy2(src_file, dest_path)
    print(f"  [+] {dest_path}")

for theme_dir in THEMES:
    print(f"\n  Theme: {theme_dir}")
    for filename in SIZES.keys():
        safe_copy(filename, theme_dir, filename)
    safe_copy("favicon.ico", theme_dir, "favicon.ico")

# Root htdocs favicon
print(f"\n  Root htdocs:")
safe_copy("favicon.ico", ROOT_WEB, "favicon.ico")

# ─────────────────────────────────────────────
# STEP 6: Also copy SVG if exists (bonus)
# ─────────────────────────────────────────────
if os.path.exists("logo_aslops.svg"):
    for theme_dir in THEMES:
        safe_copy("logo_aslops.svg", theme_dir, "mk-logo.svg")
    print("\n  [+] SVG logo also copied as mk-logo.svg to both themes.")

# ─────────────────────────────────────────────
# DONE
# ─────────────────────────────────────────────
print("\n" + "="*55)
print("  ALL LOGOS GENERATED AND COPIED SUCCESSFULLY!")
print("="*55)
print("""
NEXT STEPS:
  1. Verify the files are in:
       checkmk-master/web/htdocs/themes/facelift/images/
       checkmk-master/web/htdocs/themes/modern-dark/images/

  2. Run the Git commands to push:
       git add .
       git commit -m "Replace CheckMK logos with ASLOPS branding"
       git push origin main
""")