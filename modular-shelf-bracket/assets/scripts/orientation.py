"""Rigid transforms between the mounted cover and its A1 mini print orientation."""
import numpy as np

RAIL_WIDTH = 18.0
MOUNT_CLEARANCE = 0.35
SHELF_GAP = 0.05
DETENT_X = 25.6


def to_print(cover, vertices):
    x, y, z = vertices.T
    return np.column_stack((-z, y, x - MOUNT_CLEARANCE))


def to_assembly(cover, vertices):
    x, y, z = vertices.T
    return np.column_stack((z + MOUNT_CLEARANCE, y, -x))
