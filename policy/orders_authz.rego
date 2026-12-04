package orders_authz

import rego.v1

# Từ chối mặc định; lý do xét đúng thứ tự như PDP Python (docs/POLICY.md).
default allow := false

principal := input.principal

request := input.request

known if {
	principal.principal_id
	principal.principal_id == request.principal_id
}

reason := "UNKNOWN_PRINCIPAL" if {
	not known
} else := "ROLE_DENIED" if {
	principal.role != "agent"
} else := "ACTION_DENIED" if {
	request.action != "read"
} else := "RESOURCE_DENIED" if {
	request.resource != "orders_agent"
} else := "REGION_DENIED" if {
	not region_matches
} else := "ALLOW_REGION"

region_matches if {
	principal.region != null
	request.region == principal.region
}

allow if reason == "ALLOW_REGION"

# Vùng lấy từ registry tin cậy, chỉ có khi cho phép.
region := principal.region if allow
