"""Check AURA cloud provider configuration without exposing API keys."""
import ai_router
print(ai_router.provider_status())
print("Configured providers:", len(ai_router.get_candidates()))
