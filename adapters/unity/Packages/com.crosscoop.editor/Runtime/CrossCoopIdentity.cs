using UnityEngine;

namespace CrossCoop
{
    [DisallowMultipleComponent]
    public sealed class CrossCoopIdentity : MonoBehaviour
    {
        [SerializeField] private string entityId;

        public string EntityId
        {
            get
            {
                if (string.IsNullOrEmpty(entityId))
                    entityId = System.Guid.NewGuid().ToString();
                return entityId;
            }
            set => entityId = value;
        }
    }
}
