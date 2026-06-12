namespace CrossCoop
{
    public static class CrossCoopCoordinates
    {
        public static float[] UnityToCanonicalPosition(float x, float y, float z)
            => new[] { x, y, -z };

        public static float[] CanonicalToUnityPosition(float x, float y, float z)
            => new[] { x, y, -z };

        public static float[] UnityToCanonicalQuaternion(float x, float y, float z, float w)
            => new[] { -x, -y, z, w };

        public static float[] CanonicalToUnityQuaternion(float x, float y, float z, float w)
            => new[] { -x, -y, z, w };
    }
}
