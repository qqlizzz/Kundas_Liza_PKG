import math


class Vec3:
    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.x = float(x)
        self.y = float(y)
        self.z = float(z)

    def __add__(self, o):
        return Vec3(self.x + o.x, self.y + o.y, self.z + o.z)

    def __sub__(self, o):
        return Vec3(self.x - o.x, self.y - o.y, self.z - o.z)

    def __mul__(self, s):
        return Vec3(self.x * s, self.y * s, self.z * s)

    def __truediv__(self, s):
        return Vec3(self.x / s, self.y / s, self.z / s)

    def dot(self, o):
        return self.x * o.x + self.y * o.y + self.z * o.z

    def cross(self, o):
        return Vec3(
            self.y * o.z - self.z * o.y,
            self.z * o.x - self.x * o.z,
            self.x * o.y - self.y * o.x,
        )

    def length(self):
        return math.sqrt(self.x * self.x + self.y * self.y + self.z * self.z)

    def normalized(self):
        l = self.length()
        if l < 1e-12:
            return Vec3(0.0, 0.0, 0.0)
        return Vec3(self.x / l, self.y / l, self.z / l)

    def to_tuple(self):
        return (self.x, self.y, self.z)


class Vec4:
    def __init__(self, x=0.0, y=0.0, z=0.0, w=1.0):
        self.x = float(x)
        self.y = float(y)
        self.z = float(z)
        self.w = float(w)

    def to_vec3(self):
        if abs(self.w) > 1e-12:
            return Vec3(self.x / self.w, self.y / self.w, self.z / self.w)
        return Vec3(self.x, self.y, self.z)


class Mat4:
    def __init__(self, m=None):
        if m is None:
            self.m = [
                [1.0, 0.0, 0.0, 0.0],
                [0.0, 1.0, 0.0, 0.0],
                [0.0, 0.0, 1.0, 0.0],
                [0.0, 0.0, 0.0, 1.0],
            ]
        else:
            self.m = [[float(m[r][c]) for c in range(4)] for r in range(4)]

    @staticmethod
    def identity():
        return Mat4()

    def __matmul__(self, o):
        res = [[0.0] * 4 for _ in range(4)]
        a = self.m
        b = o.m
        for i in range(4):
            for k in range(4):
                aik = a[i][k]
                if aik != 0.0:
                    for j in range(4):
                        res[i][j] += aik * b[k][j]
        return Mat4(res)

    def mul_vec4(self, v):
        m = self.m
        return Vec4(
            m[0][0] * v.x + m[0][1] * v.y + m[0][2] * v.z + m[0][3] * v.w,
            m[1][0] * v.x + m[1][1] * v.y + m[1][2] * v.z + m[1][3] * v.w,
            m[2][0] * v.x + m[2][1] * v.y + m[2][2] * v.z + m[2][3] * v.w,
            m[3][0] * v.x + m[3][1] * v.y + m[3][2] * v.z + m[3][3] * v.w,
        )

    def mul_point(self, p):
        m = self.m
        x = m[0][0] * p[0] + m[0][1] * p[1] + m[0][2] * p[2] + m[0][3] * p[3]
        y = m[1][0] * p[0] + m[1][1] * p[1] + m[1][2] * p[2] + m[1][3] * p[3]
        z = m[2][0] * p[0] + m[2][1] * p[1] + m[2][2] * p[2] + m[2][3] * p[3]
        w = m[3][0] * p[0] + m[3][1] * p[1] + m[3][2] * p[2] + m[3][3] * p[3]
        return (x, y, z, w)

    def determinant_3x3(self):
        m = self.m
        return (
            m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
            - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
            + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0])
        )

    @staticmethod
    def translation(dx, dy, dz):
        return Mat4([
            [1.0, 0.0, 0.0, dx],
            [0.0, 1.0, 0.0, dy],
            [0.0, 0.0, 1.0, dz],
            [0.0, 0.0, 0.0, 1.0],
        ])

    @staticmethod
    def scaling(sx, sy, sz):
        return Mat4([
            [sx, 0.0, 0.0, 0.0],
            [0.0, sy, 0.0, 0.0],
            [0.0, 0.0, sz, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ])

    @staticmethod
    def rotation_x(deg):
        r = math.radians(deg)
        c, s = math.cos(r), math.sin(r)
        return Mat4([
            [1.0, 0.0, 0.0, 0.0],
            [0.0, c, -s, 0.0],
            [0.0, s, c, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ])

    @staticmethod
    def rotation_y(deg):
        r = math.radians(deg)
        c, s = math.cos(r), math.sin(r)
        return Mat4([
            [c, 0.0, s, 0.0],
            [0.0, 1.0, 0.0, 0.0],
            [-s, 0.0, c, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ])

    @staticmethod
    def rotation_z(deg):
        r = math.radians(deg)
        c, s = math.cos(r), math.sin(r)
        return Mat4([
            [c, -s, 0.0, 0.0],
            [s, c, 0.0, 0.0],
            [0.0, 0.0, 1.0, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ])

    @staticmethod
    def rotation_arbitrary_axis(p1, p2, deg):
        v1 = Vec3(*p1)
        v2 = Vec3(*p2)
        axis = v2 - v1
        if axis.length() < 1e-12:
            return Mat4.identity()
        u = axis.normalized()
        ux, uy, uz = u.x, u.y, u.z
        r = math.radians(deg)
        c = math.cos(r)
        s = math.sin(r)
        t = 1.0 - c
        rot = Mat4([
            [t * ux * ux + c, t * ux * uy - s * uz, t * ux * uz + s * uy, 0.0],
            [t * ux * uy + s * uz, t * uy * uy + c, t * uy * uz - s * ux, 0.0],
            [t * ux * uz - s * uy, t * uy * uz + s * ux, t * uz * uz + c, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ])
        t_to_origin = Mat4.translation(-v1.x, -v1.y, -v1.z)
        t_back = Mat4.translation(v1.x, v1.y, v1.z)
        return t_back @ rot @ t_to_origin

    @staticmethod
    def look_at(eye, target, up):
        f = (target - eye).normalized()
        if f.length() < 1e-12:
            f = Vec3(0.0, 0.0, -1.0)
        r = f.cross(up).normalized()
        if r.length() < 1e-12:
            alt_up = Vec3(0.0, 0.0, 1.0) if abs(f.y) > 0.99 else Vec3(0.0, 1.0, 0.0)
            r = f.cross(alt_up).normalized()
        u = r.cross(f)
        return Mat4([
            [r.x, r.y, r.z, -r.dot(eye)],
            [u.x, u.y, u.z, -u.dot(eye)],
            [-f.x, -f.y, -f.z, f.dot(eye)],
            [0.0, 0.0, 0.0, 1.0],
        ])

    @staticmethod
    def perspective(fov_deg, aspect, near, far):
        f = 1.0 / math.tan(math.radians(fov_deg) * 0.5)
        nf = 1.0 / (near - far)
        return Mat4([
            [f / aspect, 0.0, 0.0, 0.0],
            [0.0, f, 0.0, 0.0],
            [0.0, 0.0, (far + near) * nf, 2.0 * far * near * nf],
            [0.0, 0.0, -1.0, 0.0],
        ])
