SINGLE_MATERIAL = {"plain":"white","owl":"terracotta"}
COLORS = {**{name:("monochrome",) for name in SINGLE_MATERIAL},
          "cloud":("white","black"),
          "unicorn":("white","black","pink","gold")}
SWATCHES = {"terracotta":"#BB7859","white":"#FFFFFF","black":"#000000","green":"#47AA72","pink":"#F695BA",
            "gold":"#E6AF42"}


def cover_stl(name, color):
    if name == "cloud":
        variant = color if color == "monochrome" else "ams-" + color
        return f"bracket-v1-cloud-{variant}.stl"
    return color + ".stl"
