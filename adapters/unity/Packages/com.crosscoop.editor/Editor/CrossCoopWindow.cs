using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.IO;
using System.Net.Sockets;
using System.Text;
using System.Threading;
using UnityEditor;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace CrossCoop.Editor
{
    [Serializable] internal sealed class Vec3Data { public float x, y, z; }
    [Serializable] internal sealed class QuatData { public float x, y, z, w; }
    [Serializable] internal sealed class TransformData
    {
        public float[] translation;
        public float[] rotation;
        public float[] scale;
    }
    [Serializable] internal sealed class MeshData
    {
        public float[] vertices;
        public int[] triangles;
    }
    [Serializable] internal sealed class EntityData
    {
        public string entity_id;
        public string name;
        public string entity_type;
        public string parent_id;
        public TransformData transform;
        public bool visible = true;
        public string owner_id;
        public MeshData mesh;
    }
    [Serializable] internal sealed class DataPayload
    {
        public string peer_id;
        public string name;
        public string host_app;
        public string room_id;
        public string token;
        public bool create_room;
        public string entity_id;
        public EntityData entity;
        public EntityData[] entities;
    }
    [Serializable] internal sealed class Envelope
    {
        public string protocol = "crosscoop";
        public int protocol_version = 1;
        public string kind;
        public string message_id;
        public string sender_id;
        public string room_id;
        public long sequence;
        public long timestamp_ms;
        public DataPayload data = new DataPayload();
    }

    internal sealed class CrossCoopConnection : IDisposable
    {
        private readonly ConcurrentQueue<Envelope> incoming = new();
        private readonly ConcurrentQueue<Envelope> outgoing = new();
        private TcpClient tcp;
        private Thread thread;
        private volatile bool running;
        internal readonly string PeerId = Guid.NewGuid().ToString();
        internal string RoomId = "";
        internal string Token = "";
        internal bool Running => running;

        internal void Connect(string host, int port, string name, string room, string token, bool create)
        {
            Dispose();
            tcp = new TcpClient();
            tcp.Connect(host, port);
            running = true;
            Send("hello", new DataPayload {
                peer_id = PeerId, name = name, host_app = "unity-" + Application.unityVersion,
                room_id = room, token = token, create_room = create
            });
            thread = new Thread(NetworkLoop) { IsBackground = true };
            thread.Start();
        }

        internal void Send(string kind, DataPayload data)
        {
            outgoing.Enqueue(new Envelope {
                kind = kind, message_id = Guid.NewGuid().ToString(),
                sender_id = PeerId, room_id = RoomId,
                timestamp_ms = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds(), data = data
            });
        }

        internal bool TryReceive(out Envelope value) => incoming.TryDequeue(out value);

        private void NetworkLoop()
        {
            try
            {
                using NetworkStream stream = tcp.GetStream();
                using StreamReader reader = new(stream, Encoding.UTF8);
                using StreamWriter writer = new(stream, new UTF8Encoding(false)) { AutoFlush = true };
                while (running)
                {
                    while (outgoing.TryDequeue(out Envelope sent))
                        writer.WriteLine(JsonUtility.ToJson(sent));
                    if (stream.DataAvailable)
                    {
                        string line = reader.ReadLine();
                        if (line == null) break;
                        Envelope received = JsonUtility.FromJson<Envelope>(line);
                        if (received.kind == "welcome")
                        {
                            RoomId = received.data.room_id;
                            Token = received.data.token;
                        }
                        incoming.Enqueue(received);
                    }
                    Thread.Sleep(10);
                }
            }
            catch (Exception exception)
            {
                Debug.LogWarning("Cross Coop network stopped: " + exception.Message);
            }
            finally { running = false; }
        }

        public void Dispose()
        {
            running = false;
            tcp?.Close();
            tcp = null;
            if (thread != null && thread != Thread.CurrentThread)
                thread.Join(500);
            thread = null;
        }
    }

    public sealed class CrossCoopWindow : EditorWindow
    {
        private readonly Dictionary<string, string> hashes = new();
        private CrossCoopConnection connection;
        private string host = "127.0.0.1", playerName = "Unity User", room = "", token = "";
        private int port = 8765;
        private double lastScan;
        private bool applying;

        [MenuItem("Window/Cross-DCC Live Coop")]
        public static void Open() => GetWindow<CrossCoopWindow>("Cross Coop");

        private void OnEnable()
        {
            connection = new CrossCoopConnection();
            EditorApplication.update += Tick;
        }

        private void OnDisable()
        {
            EditorApplication.update -= Tick;
            connection?.Dispose();
        }

        private void OnGUI()
        {
            host = EditorGUILayout.TextField("Server", host);
            port = EditorGUILayout.IntField("Port", port);
            playerName = EditorGUILayout.TextField("Name", playerName);
            room = EditorGUILayout.TextField("Room", room);
            token = EditorGUILayout.PasswordField("Token", token);
            using (new EditorGUILayout.HorizontalScope())
            {
                if (GUILayout.Button("Create Room")) Connect(true);
                if (GUILayout.Button("Join Room")) Connect(false);
            }
            if (GUILayout.Button("Disconnect")) connection.Dispose();
            if (connection.Running && !string.IsNullOrEmpty(connection.RoomId))
            {
                room = connection.RoomId;
                token = connection.Token;
                if (GUILayout.Button("Copy Invite"))
                    EditorGUIUtility.systemCopyBuffer =
                        "crosscoop://" + connection.RoomId + "?token=" + connection.Token;
            }
            EditorGUILayout.HelpBox(
                connection.Running ? "Connected: " + connection.RoomId : "Disconnected",
                connection.Running ? MessageType.Info : MessageType.None);
        }

        private void Connect(bool create)
        {
            connection.Connect(host, port, playerName, room, token, create);
        }

        private static CrossCoopIdentity Identity(GameObject value)
        {
            CrossCoopIdentity identity = value.GetComponent<CrossCoopIdentity>();
            if (!identity)
            {
                identity = Undo.AddComponent<CrossCoopIdentity>(value);
                EditorUtility.SetDirty(value);
            }
            _ = identity.EntityId;
            return identity;
        }

        private static EntityData Serialize(GameObject value)
        {
            Transform transform = value.transform;
            Vector3 p = transform.position;
            Quaternion q = transform.rotation;
            Vector3 s = transform.lossyScale;
            float[] canonicalPosition = CrossCoopCoordinates.UnityToCanonicalPosition(
                p.x, p.y, p.z);
            float[] canonicalRotation = CrossCoopCoordinates.UnityToCanonicalQuaternion(
                q.x, q.y, q.z, q.w);
            EntityData entity = new EntityData {
                entity_id = Identity(value).EntityId,
                name = value.name,
                entity_type = "game_object",
                parent_id = transform.parent ? Identity(transform.parent.gameObject).EntityId : null,
                transform = new TransformData {
                    translation = canonicalPosition,
                    rotation = canonicalRotation,
                    scale = new [] { s.x, s.y, s.z }
                },
                visible = value.activeSelf
            };
            MeshFilter filter = value.GetComponent<MeshFilter>();
            if (filter && filter.sharedMesh)
            {
                Vector3[] nativeVertices = filter.sharedMesh.vertices;
                int[] nativeTriangles = filter.sharedMesh.triangles;
                float[] vertices = new float[nativeVertices.Length * 3];
                int[] triangles = new int[nativeTriangles.Length];
                for (int index = 0; index < nativeVertices.Length; index++)
                {
                    vertices[index * 3] = nativeVertices[index].x;
                    vertices[index * 3 + 1] = nativeVertices[index].y;
                    vertices[index * 3 + 2] = -nativeVertices[index].z;
                }
                for (int index = 0; index < nativeTriangles.Length; index += 3)
                {
                    triangles[index] = nativeTriangles[index];
                    triangles[index + 1] = nativeTriangles[index + 2];
                    triangles[index + 2] = nativeTriangles[index + 1];
                }
                entity.mesh = new MeshData { vertices = vertices, triangles = triangles };
            }
            return entity;
        }

        private static string Hash(EntityData value) => JsonUtility.ToJson(value);

        private GameObject Find(string entityId)
        {
            foreach (CrossCoopIdentity identity in FindObjectsByType<CrossCoopIdentity>(
                         FindObjectsInactive.Include, FindObjectsSortMode.None))
                if (identity.EntityId == entityId) return identity.gameObject;
            return null;
        }

        private void Apply(EntityData entity)
        {
            if (entity == null || entity.owner_id == connection.PeerId) return;
            applying = true;
            try
            {
                GameObject value = Find(entity.entity_id);
                if (!value)
                {
                    value = new GameObject(entity.name ?? "Remote");
                    Undo.RegisterCreatedObjectUndo(value, "Cross Coop Create");
                    Identity(value).EntityId = entity.entity_id;
                }
                if (entity.mesh != null && entity.mesh.vertices != null &&
                    entity.mesh.triangles != null && entity.mesh.vertices.Length % 3 == 0)
                {
                    MeshFilter filter = value.GetComponent<MeshFilter>();
                    if (!filter) filter = Undo.AddComponent<MeshFilter>(value);
                    if (!value.GetComponent<MeshRenderer>())
                        Undo.AddComponent<MeshRenderer>(value);
                    Mesh mesh = filter.sharedMesh;
                    if (!mesh)
                    {
                        mesh = new Mesh { name = value.name + " CrossCoop Mesh" };
                        filter.sharedMesh = mesh;
                    }
                    Vector3[] vertices = new Vector3[entity.mesh.vertices.Length / 3];
                    for (int index = 0; index < vertices.Length; index++)
                        vertices[index] = new Vector3(
                            entity.mesh.vertices[index * 3],
                            entity.mesh.vertices[index * 3 + 1],
                            -entity.mesh.vertices[index * 3 + 2]);
                    int[] triangles = new int[entity.mesh.triangles.Length];
                    for (int index = 0; index < triangles.Length; index += 3)
                    {
                        triangles[index] = entity.mesh.triangles[index];
                        triangles[index + 1] = entity.mesh.triangles[index + 2];
                        triangles[index + 2] = entity.mesh.triangles[index + 1];
                    }
                    mesh.Clear();
                    mesh.vertices = vertices;
                    mesh.triangles = triangles;
                    mesh.RecalculateNormals();
                    mesh.RecalculateBounds();
                }
                Undo.RecordObject(value.transform, "Cross Coop Transform");
                float[] p = entity.transform.translation;
                float[] q = entity.transform.rotation;
                float[] s = entity.transform.scale;
                float[] nativePosition = CrossCoopCoordinates.CanonicalToUnityPosition(
                    p[0], p[1], p[2]);
                float[] nativeRotation = CrossCoopCoordinates.CanonicalToUnityQuaternion(
                    q[0], q[1], q[2], q[3]);
                value.transform.position = new Vector3(
                    nativePosition[0], nativePosition[1], nativePosition[2]);
                value.transform.rotation = new Quaternion(
                    nativeRotation[0], nativeRotation[1],
                    nativeRotation[2], nativeRotation[3]);
                value.transform.localScale = new Vector3(s[0], s[1], s[2]);
                value.SetActive(entity.visible);
                GameObject parent = string.IsNullOrEmpty(entity.parent_id) ? null : Find(entity.parent_id);
                value.transform.SetParent(parent ? parent.transform : null, true);
                hashes[entity.entity_id] = Hash(Serialize(value));
            }
            finally { applying = false; }
        }

        private void Tick()
        {
            while (connection.TryReceive(out Envelope message))
            {
                if (message.kind == "snapshot" && message.data.entities != null)
                    foreach (EntityData entity in message.data.entities) Apply(entity);
                else if (message.kind == "entity_upsert") Apply(message.data.entity);
                else if (message.kind == "entity_delete")
                {
                    GameObject value = Find(message.data.entity_id);
                    if (value) Undo.DestroyObjectImmediate(value);
                }
            }
            if (!connection.Running || applying || EditorApplication.timeSinceStartup - lastScan < 0.15)
                return;
            lastScan = EditorApplication.timeSinceStartup;
            HashSet<string> current = new();
            foreach (GameObject root in SceneManager.GetActiveScene().GetRootGameObjects())
                ScanHierarchy(root.transform, current);
            foreach (string deleted in new List<string>(hashes.Keys))
                if (!current.Contains(deleted))
                {
                    connection.Send("entity_delete", new DataPayload { entity_id = deleted });
                    hashes.Remove(deleted);
                }
        }

        private void ScanHierarchy(Transform root, HashSet<string> current)
        {
            EntityData entity = Serialize(root.gameObject);
            current.Add(entity.entity_id);
            string hash = Hash(entity);
            if (!hashes.TryGetValue(entity.entity_id, out string old) || old != hash)
            {
                connection.Send("entity_upsert", new DataPayload { entity = entity });
                hashes[entity.entity_id] = hash;
            }
            foreach (Transform child in root) ScanHierarchy(child, current);
        }
    }
}
