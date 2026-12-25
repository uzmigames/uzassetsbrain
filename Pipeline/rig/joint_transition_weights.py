"""Bounded surface-distance skin weights for selected rigid-segment seams."""
import heapq

import numpy as np


def transition(vertices, edges, labels, seam, parent, child, width=0.06):
    if not np.isfinite(width) or width <= 0:
        raise ValueError('transition width must be positive and finite')
    allowed = (labels == parent) | (labels == child)
    allowed[seam] = True
    adjacency = [[] for _ in vertices]
    for a, b in edges:
        if allowed[a] and allowed[b]:
            length = float(np.linalg.norm(vertices[a] - vertices[b]))
            adjacency[a].append((int(b), length))
            adjacency[b].append((int(a), length))
    distance = np.full(len(vertices), np.inf)
    queue = []
    for i in seam:
        distance[i] = 0.0
        heapq.heappush(queue, (0.0, int(i)))
    while queue:
        current, i = heapq.heappop(queue)
        if current != distance[i]:
            continue
        for j, length in adjacency[i]:
            candidate = current + length
            if candidate < width and candidate < distance[j]:
                distance[j] = candidate
                heapq.heappush(queue, (candidate, j))
    ids = np.flatnonzero(distance < width)
    sign = np.where(labels[ids] == child, 1.0, -1.0)
    child_weight = 0.5 + 0.5 * sign * distance[ids] / width
    return ids, child_weight
