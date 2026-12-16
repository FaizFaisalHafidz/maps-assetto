"""
coordinate.py — Real-world (WGS84) <-> Blender coordinate conversion.

Pure Python (no bpy), so it can be tested outside Blender.

Coordinate chain
----------------
    latitude, longitude, elevation   (WGS84 degrees + metres)
            |
            |  Local Transverse Mercator, centred on the project origin,
            |  scale factor k0 = 1.0  (Krueger series to n^4, sub-mm accuracy)
            v
    local metres: x = East, y = North, z = elevation - origin elevation
            |
            v
    Blender: X = East, Y = North, Z = Up, 1 Blender unit = 1 metre

Why a local Transverse Mercator and not UTM?
    UTM uses k0 = 0.9996 and Bandung is ~290 km from the UTM 48S central
    meridian, so UTM distances there are off by ~0.06 % (~0.6 m per km).
    A TM projection centred on our own origin with k0 = 1 has a scale error
    of only ~x^2 / (2 R^2): about 0.000001 at 10 km from the origin.
    That keeps the map 1:1.

Why not raw ECEF / ENU?
    ENU "up" bends away from real elevation because of Earth curvature
    (~2 m drop at 5 km). We want Z to be the real elevation, so horizontal
    position comes from the projection and Z comes straight from elevation.

IMPORTANT: choose the project origin ONCE (data/project.json) and never move
it after real assets are placed. Every area (Asia Afrika, Alun-Alun, Braga,
...) must share the same origin so they line up without re-work.
"""

import math

# --- WGS84 ellipsoid ---------------------------------------------------------
WGS84_A = 6378137.0                 # semi-major axis (m)
WGS84_F = 1.0 / 298.257223563       # flattening
WGS84_B = WGS84_A * (1.0 - WGS84_F)  # semi-minor axis (m)

# --- Krueger series coefficients (Karney 2011), up to n^4 --------------------
_N = WGS84_F / (2.0 - WGS84_F)
_N2, _N3, _N4 = _N ** 2, _N ** 3, _N ** 4
_A_RECT = WGS84_A / (1.0 + _N) * (1.0 + _N2 / 4.0 + _N4 / 64.0)

_ALPHA = (
    _N / 2.0 - 2.0 * _N2 / 3.0 + 5.0 * _N3 / 16.0 + 41.0 * _N4 / 180.0,
    13.0 * _N2 / 48.0 - 3.0 * _N3 / 5.0 + 557.0 * _N4 / 1440.0,
    61.0 * _N3 / 240.0 - 103.0 * _N4 / 140.0,
    49561.0 * _N4 / 161280.0,
)
_BETA = (
    _N / 2.0 - 2.0 * _N2 / 3.0 + 37.0 * _N3 / 96.0 - _N4 / 360.0,
    _N2 / 48.0 + _N3 / 15.0 - 437.0 * _N4 / 1440.0,
    17.0 * _N3 / 480.0 - 37.0 * _N4 / 840.0,
    4397.0 * _N4 / 161280.0,
)
_E_SQRT_TERM = 2.0 * math.sqrt(_N) / (1.0 + _N)  # = first eccentricity e


def _tm_forward(lat_deg, lon_deg, lon0_deg, k0=1.0):
    """Transverse Mercator forward. Returns (easting, northing) in metres,
    measured from the central meridian and the equator (no false offsets)."""
    phi = math.radians(lat_deg)
    dlam = math.radians(lon_deg - lon0_deg)

    sin_phi = math.sin(phi)
    t = math.sinh(math.atanh(sin_phi) - _E_SQRT_TERM * math.atanh(_E_SQRT_TERM * sin_phi))
    xi_p = math.atan2(t, math.cos(dlam))
    eta_p = math.atanh(math.sin(dlam) / math.sqrt(1.0 + t * t))

    xi, eta = xi_p, eta_p
    for j, a in enumerate(_ALPHA, start=1):
        xi += a * math.sin(2 * j * xi_p) * math.cosh(2 * j * eta_p)
        eta += a * math.cos(2 * j * xi_p) * math.sinh(2 * j * eta_p)

    return k0 * _A_RECT * eta, k0 * _A_RECT * xi


def _tm_inverse(easting, northing, lon0_deg, k0=1.0):
    """Transverse Mercator inverse. Input as returned by _tm_forward."""
    xi = northing / (k0 * _A_RECT)
    eta = easting / (k0 * _A_RECT)

    xi_p, eta_p = xi, eta
    for j, b in enumerate(_BETA, start=1):
        xi_p -= b * math.sin(2 * j * xi) * math.cosh(2 * j * eta)
        eta_p -= b * math.cos(2 * j * xi) * math.sinh(2 * j * eta)

    # Conformal latitude chi, as tan(chi)
    tau_p = math.sin(xi_p) / math.hypot(math.sinh(eta_p), math.cos(xi_p))
    phi = math.atan(_tau_from_conformal(tau_p))
    lam = math.atan2(math.sinh(eta_p), math.cos(xi_p))
    return math.degrees(phi), lon0_deg + math.degrees(lam)


def _tau_from_conformal(tau_p):
    """Solve tan(phi) from tan(conformal latitude) with Newton (Karney 2011).
    Exact to machine precision, converges in 2-3 iterations."""
    e = _E_SQRT_TERM
    e2 = e * e
    tau = tau_p
    for _ in range(10):
        sigma = math.sinh(e * math.atanh(e * tau / math.sqrt(1.0 + tau * tau)))
        tau_p_i = tau * math.sqrt(1.0 + sigma * sigma) - sigma * math.sqrt(1.0 + tau * tau)
        d_tau = ((tau_p - tau_p_i) / math.sqrt(1.0 + tau_p_i * tau_p_i)
                 * (1.0 + (1.0 - e2) * tau * tau)
                 / ((1.0 - e2) * math.sqrt(1.0 + tau * tau)))
        tau += d_tau
        if abs(d_tau) < 1e-15 * max(1.0, abs(tau)):
            break
    return tau


class GeoReference:
    """Converts between WGS84 and local/Blender metres around a fixed origin.

    origin_lat, origin_lon : project origin in decimal degrees (WGS84)
    origin_ele             : elevation (m) that maps to Blender Z = 0
    """

    def __init__(self, origin_lat, origin_lon, origin_ele=0.0):
        if not (-90.0 <= origin_lat <= 90.0) or not (-180.0 <= origin_lon <= 180.0):
            raise ValueError(f"Invalid origin lat/lon: {origin_lat}, {origin_lon}")
        self.origin_lat = float(origin_lat)
        self.origin_lon = float(origin_lon)
        self.origin_ele = float(origin_ele)
        # Northing of the origin itself, so the origin becomes y = 0.
        _, self._origin_northing = _tm_forward(self.origin_lat, self.origin_lon, self.origin_lon)

    # -- WGS84 -> local -------------------------------------------------------
    def to_local(self, lat, lon, ele=None):
        """(lat, lon, ele) -> (x_east, y_north, z_up) in metres.
        ele=None (UNKNOWN) maps to z = 0.0; callers should flag it."""
        e, n = _tm_forward(lat, lon, self.origin_lon)
        z = 0.0 if ele is None else float(ele) - self.origin_ele
        return e, n - self._origin_northing, z

    # -- local -> WGS84 -------------------------------------------------------
    def to_wgs84(self, x, y, z=0.0):
        """(x_east, y_north, z_up) metres -> (lat, lon, ele)."""
        lat, lon = _tm_inverse(x, y + self._origin_northing, self.origin_lon)
        return lat, lon, z + self.origin_ele

    def scale_factor_at(self, x):
        """Approximate point scale factor at easting x (1.0 = perfect)."""
        return 1.0 + (x * x) / (2.0 * WGS84_A * WGS84_A)

    def __repr__(self):
        return (f"GeoReference(origin_lat={self.origin_lat:.8f}, "
                f"origin_lon={self.origin_lon:.8f}, origin_ele={self.origin_ele:.3f})")


# --- Independent check: Vincenty inverse (ellipsoidal geodesic distance) ----
def geodesic_distance(lat1, lon1, lat2, lon2, max_iter=200, tol=1e-12):
    """Ellipsoidal distance in metres between two WGS84 points (Vincenty).

    Independent of the projection, so it is used to verify that projected
    lengths in Blender match real-world lengths.
    """
    if lat1 == lat2 and lon1 == lon2:
        return 0.0
    a, b, f = WGS84_A, WGS84_B, WGS84_F
    L = math.radians(lon2 - lon1)
    U1 = math.atan((1 - f) * math.tan(math.radians(lat1)))
    U2 = math.atan((1 - f) * math.tan(math.radians(lat2)))
    sinU1, cosU1 = math.sin(U1), math.cos(U1)
    sinU2, cosU2 = math.sin(U2), math.cos(U2)

    lam = L
    for _ in range(max_iter):
        sin_lam, cos_lam = math.sin(lam), math.cos(lam)
        sin_sigma = math.hypot(cosU2 * sin_lam, cosU1 * sinU2 - sinU1 * cosU2 * cos_lam)
        if sin_sigma == 0.0:
            return 0.0
        cos_sigma = sinU1 * sinU2 + cosU1 * cosU2 * cos_lam
        sigma = math.atan2(sin_sigma, cos_sigma)
        sin_alpha = cosU1 * cosU2 * sin_lam / sin_sigma
        cos2_alpha = 1.0 - sin_alpha * sin_alpha
        cos_2sm = cos_sigma - 2.0 * sinU1 * sinU2 / cos2_alpha if cos2_alpha != 0.0 else 0.0
        C = f / 16.0 * cos2_alpha * (4.0 + f * (4.0 - 3.0 * cos2_alpha))
        lam_prev = lam
        lam = L + (1.0 - C) * f * sin_alpha * (
            sigma + C * sin_sigma * (cos_2sm + C * cos_sigma * (-1.0 + 2.0 * cos_2sm * cos_2sm)))
        if abs(lam - lam_prev) < tol:
            break
    else:
        raise ArithmeticError("Vincenty did not converge (near-antipodal points?)")

    u2 = cos2_alpha * (a * a - b * b) / (b * b)
    A = 1.0 + u2 / 16384.0 * (4096.0 + u2 * (-768.0 + u2 * (320.0 - 175.0 * u2)))
    B = u2 / 1024.0 * (256.0 + u2 * (-128.0 + u2 * (74.0 - 47.0 * u2)))
    d_sigma = B * sin_sigma * (cos_2sm + B / 4.0 * (
        cos_sigma * (-1.0 + 2.0 * cos_2sm * cos_2sm)
        - B / 6.0 * cos_2sm * (-3.0 + 4.0 * sin_sigma * sin_sigma) * (-3.0 + 4.0 * cos_2sm * cos_2sm)))
    return b * A * (sigma - d_sigma)


def polyline_geodesic_length(latlon_points):
    """Sum of Vincenty distances along a list of (lat, lon) points."""
    return sum(geodesic_distance(p[0], p[1], q[0], q[1])
               for p, q in zip(latlon_points, latlon_points[1:]))
