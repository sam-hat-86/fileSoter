import os
from PIL import Image, ImageDraw

def create_app_icon():
    os.makedirs("assets", exist_ok=True)
    sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
    images = []

    for size in sizes:
        img = Image.new("RGBA", size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        w, h = size
        padding = max(1, int(w * 0.08))
        
        # Rounded background card (Dark indigo/blue gradient-like)
        corner = max(2, int(w * 0.18))
        draw.rounded_rectangle(
            [padding, padding, w - padding, h - padding],
            radius=corner,
            fill=(30, 41, 59, 255), # slate-800
            outline=(99, 102, 241, 255), # indigo-500
            width=max(1, int(w * 0.03))
        )
        
        # Folder tab
        tab_w = int(w * 0.38)
        tab_h = int(h * 0.16)
        draw.rounded_rectangle(
            [padding + int(w * 0.08), padding + int(h * 0.12), padding + int(w * 0.08) + tab_w, padding + int(h * 0.12) + tab_h],
            radius=max(1, corner // 2),
            fill=(79, 70, 229, 255) # indigo-600
        )
        
        # Main folder body
        draw.rounded_rectangle(
            [padding + int(w * 0.08), padding + int(h * 0.22), w - padding - int(w * 0.08), h - padding - int(h * 0.14)],
            radius=max(2, corner // 2),
            fill=(99, 102, 241, 255), # indigo-500
            outline=(165, 180, 252, 255),
            width=max(1, int(w * 0.02))
        )

        # Arrow indicating sorting (down/right or right arrow)
        cx, cy = w // 2, int(h * 0.54)
        aw = int(w * 0.16)
        ah = int(h * 0.14)
        draw.polygon(
            [
                (cx - aw, cy - ah // 2),
                (cx, cy - ah // 2),
                (cx, cy - ah),
                (cx + aw, cy),
                (cx, cy + ah),
                (cx, cy + ah // 2),
                (cx - aw, cy + ah // 2)
            ],
            fill=(255, 255, 255, 255)
        )
        images.append(img)

    icon_path = os.path.join("assets", "icon.ico")
    images[0].save(icon_path, format="ICO", sizes=[(s[0], s[1]) for s in sizes], append_images=images[1:])
    print(f"Created icon at {icon_path}")

if __name__ == "__main__":
    create_app_icon()
