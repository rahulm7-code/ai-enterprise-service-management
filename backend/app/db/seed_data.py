"""Fictional V1 seed master data and policy from BR-001."""

USERS = (
    ("employee1@example.invalid", "Employee One", "EMPLOYEE"),
    ("employee2@example.invalid", "Employee Two", "EMPLOYEE"),
    ("analyst@example.invalid", "Service Desk Analyst", "ANALYST"),
    ("manager@example.invalid", "Service Manager", "MANAGER"),
)

TEAMS = {
    "IAM": "Identity & Access Support",
    "NETWORK": "Network Support",
    "APPLICATIONS": "Enterprise Applications",
    "SERVICE_DESK": "Service Desk",
}

PRIORITY_RULES = {
    ("HIGH", "HIGH"): "P1",
    ("HIGH", "MEDIUM"): "P2",
    ("HIGH", "LOW"): "P3",
    ("MEDIUM", "HIGH"): "P2",
    ("MEDIUM", "MEDIUM"): "P3",
    ("MEDIUM", "LOW"): "P4",
    ("LOW", "HIGH"): "P3",
    ("LOW", "MEDIUM"): "P4",
    ("LOW", "LOW"): "P4",
}

ROUTING_RULES = {
    "IDENTITY_ACCESS": "IAM",
    "NETWORK": "NETWORK",
    "APPLICATION": "APPLICATIONS",
    "OTHER": "SERVICE_DESK",
}

SLA_TARGETS = {"P1": 4, "P2": 8, "P3": 24, "P4": 48}
POLICY_DESCRIPTION = "BR-001 V1 initial fictional incident priority, routing and SLA policy"
