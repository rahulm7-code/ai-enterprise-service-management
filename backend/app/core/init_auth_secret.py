"""Initialize a local signing secret without printing or committing it."""

import re
import secrets

from app.core.config import ROOT_DIR, Settings

KEY_LINE = re.compile(r"^\s*(?:export\s+)?AUTH_JWT_SECRET\s*=", re.IGNORECASE)


def main() -> None:
    path = ROOT_DIR / ".env"
    if not path.is_file():
        raise SystemExit("Create the ignored .env from .env.example first")

    lines = path.read_text(encoding="utf-8").splitlines()
    matches = [index for index, line in enumerate(lines) if KEY_LINE.match(line)]
    if len(matches) > 1:
        raise SystemExit("Multiple AUTH_JWT_SECRET entries; resolve locally without sharing them")

    settings = Settings()
    secret = settings.auth_jwt_secret
    value = secret.get_secret_value() if secret is not None else ""
    if value:
        if len(value.encode("utf-8")) < 32:
            raise SystemExit("Existing signing secret is too short; replace it locally")
        print("Signing secret already configured; no changes made")
        return

    entry = f"AUTH_JWT_SECRET={secrets.token_urlsafe(48)}"
    if matches:
        lines[matches[0]] = entry
    else:
        lines.append(entry)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Local JWT signing secret initialized (not displayed)")


if __name__ == "__main__":
    main()
