using CrossCoop;

float[] point = { 1.25f, -2.5f, 3.75f };
float[] canonical = CrossCoopCoordinates.UnityToCanonicalPosition(
    point[0], point[1], point[2]);
float[] restored = CrossCoopCoordinates.CanonicalToUnityPosition(
    canonical[0], canonical[1], canonical[2]);

if (!point.SequenceEqual(restored))
    throw new Exception("Unity position conversion did not round-trip.");

float[] quaternion = { 0.1f, 0.2f, 0.3f, 0.9f };
float[] canonicalQuaternion = CrossCoopCoordinates.UnityToCanonicalQuaternion(
    quaternion[0], quaternion[1], quaternion[2], quaternion[3]);
float[] restoredQuaternion = CrossCoopCoordinates.CanonicalToUnityQuaternion(
    canonicalQuaternion[0], canonicalQuaternion[1],
    canonicalQuaternion[2], canonicalQuaternion[3]);

if (!quaternion.SequenceEqual(restoredQuaternion))
    throw new Exception("Unity quaternion conversion did not round-trip.");

Console.WriteLine("UNITY_COORDINATE_TEST_OK");
