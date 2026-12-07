import math
from math3d import Vec3, Vec4


class SoftwareRenderer:
    def __init__(self, width=560, height=460):
        self.width = max(10, int(width))
        self.height = max(10, int(height))

    def resize(self, width, height):
        self.width = max(10, int(width))
        self.height = max(10, int(height))

    def render_perspective(
        self,
        mesh,
        model_mat,
        view_mat,
        proj_mat,
        camera_eye,
        light_pos,
        axis_p1=None,
        axis_p2=None,
        wireframe=False,
        backface_cull=True,
    ):
        w = self.width
        h = self.height
        mv = view_mat @ model_mat
        mvp = proj_mat @ mv

        world_verts = []
        for v in mesh.vertices:
            tx, ty, tz, tw = model_mat.mul_point(v)
            if abs(tw) > 1e-12:
                tx, ty, tz = tx / tw, ty / tw, tz / tw
            world_verts.append(Vec3(tx, ty, tz))

        clip_verts = []
        screen_verts = []
        for v in mesh.vertices:
            cx, cy, cz, cw = mvp.mul_point(v)
            clip_verts.append((cx, cy, cz, cw))
            if cw > 1e-5:
                inv_w = 1.0 / cw
                ndc_x = cx * inv_w
                ndc_y = cy * inv_w
                ndc_z = cz * inv_w
                sx = (ndc_x + 1.0) * 0.5 * (w - 1)
                sy = (1.0 - ndc_y) * 0.5 * (h - 1)
                screen_verts.append((sx, sy, ndc_z, cw))
            else:
                screen_verts.append(None)

        neg_scale = model_mat.determinant_3x3() < 0.0
        base_r, base_g, base_b = 78, 168, 222
        ambient = 0.22

        if wireframe:
            edges_2d = []
            for a, b in mesh.edges:
                sa = screen_verts[a]
                sb = screen_verts[b]
                if sa is not None and sb is not None:
                    edges_2d.append((sa[0], sa[1], sb[0], sb[1]))
            axis_2d = self._project_axis(axis_p1, axis_p2, proj_mat @ view_mat, w, h)
            return None, edges_2d, axis_2d

        size = w * h
        zbuf = [float("inf")] * size
        cbuf = [None] * size

        for a, b, c in mesh.triangles:
            sa = screen_verts[a]
            sb = screen_verts[b]
            sc = screen_verts[c]
            if sa is None or sb is None or sc is None:
                continue

            wa = world_verts[a]
            wb = world_verts[b]
            wc = world_verts[c]
            e1 = wb - wa
            e2 = wc - wa
            normal = e1.cross(e2)
            if neg_scale:
                normal = normal * -1.0
            n_len = normal.length()
            if n_len < 1e-12:
                continue
            normal = normal / n_len

            tri_center = (wa + wb + wc) * (1.0 / 3.0)
            view_dir = camera_eye - tri_center
            if backface_cull and normal.dot(view_dir) <= 0.0:
                continue

            light_dir = (light_pos - tri_center).normalized()
            diff = max(0.0, normal.dot(light_dir))
            intensity = min(1.0, ambient + (1.0 - ambient) * diff)
            r = int(base_r * intensity)
            g = int(base_g * intensity)
            bl = int(base_b * intensity)
            color_hex = f"#{r:02x}{g:02x}{bl:02x}"

            x0, y0, z0, _ = sa
            x1, y1, z1, _ = sb
            x2, y2, z2, _ = sc

            denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
            if abs(denom) < 1e-7:
                continue
            inv_denom = 1.0 / denom

            min_x = max(0, int(math.floor(min(x0, x1, x2))))
            max_x = min(w - 1, int(math.ceil(max(x0, x1, x2))))
            min_y = max(0, int(math.floor(min(y0, y1, y2))))
            max_y = min(h - 1, int(math.ceil(max(y0, y1, y2))))
            if min_x > max_x or min_y > max_y:
                continue

            dy12 = y1 - y2
            dx21 = x2 - x1
            dy20 = y2 - y0
            dx02 = x0 - x2

            for py in range(min_y, max_y + 1):
                py_c = py + 0.5
                row_offset = py * w
                w0_row = dy12 * (min_x + 0.5 - x2) + dx21 * (py_c - y2)
                w1_row = dy20 * (min_x + 0.5 - x2) + dx02 * (py_c - y2)
                for px in range(min_x, max_x + 1):
                    alpha = w0_row * inv_denom
                    beta = w1_row * inv_denom
                    gamma = 1.0 - alpha - beta
                    if alpha >= -1e-5 and beta >= -1e-5 and gamma >= -1e-5:
                        z_val = alpha * z0 + beta * z1 + gamma * z2
                        if -1.0 <= z_val <= 1.0:
                            idx = row_offset + px
                            if z_val < zbuf[idx]:
                                zbuf[idx] = z_val
                                cbuf[idx] = color_hex
                    w0_row += dy12
                    w1_row += dy20

        axis_2d = self._project_axis(axis_p1, axis_p2, proj_mat @ view_mat, w, h)
        return cbuf, [], axis_2d

    def _project_axis(self, p1, p2, vp_mat, w, h):
        if p1 is None or p2 is None:
            return None
        v1 = Vec3(*p1)
        v2 = Vec3(*p2)
        d = v2 - v1
        if d.length() < 1e-9:
            return None
        u = d.normalized()
        a = v1 - u * 160.0
        b = v2 + u * 160.0
        pts = []
        for pt in (a, b):
            cx, cy, cz, cw = vp_mat.mul_point((pt.x, pt.y, pt.z, 1.0))
            if cw <= 1e-5:
                return None
            sx = (cx / cw + 1.0) * 0.5 * (w - 1)
            sy = (1.0 - cy / cw) * 0.5 * (h - 1)
            pts.append((sx, sy))
        return (pts[0][0], pts[0][1], pts[1][0], pts[1][1])
