from config.settings import settings

print("Langfuse Host:", settings.langfuse_host)

print(
    "Public Key configured:",
    bool(settings.langfuse_public_key)
)

print(
    "Secret Key configured:",
    bool(settings.langfuse_secret_key)
)