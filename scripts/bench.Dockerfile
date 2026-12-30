FROM docker.io/frappe/bench:v5.32.0@sha256:203c1695eed7a3da6fc5f91094cb6b7d77d74c3d8f6b193917a5afba8b4adf51
ARG CAMPUS_UID=1000
ARG CAMPUS_GID=1000
USER root
RUN test "$(id -u frappe)" = "${CAMPUS_UID}" && test "$(id -g frappe)" = "${CAMPUS_GID}" \
    || { echo "frappe UID/GID does not match CAMPUS_UID=${CAMPUS_UID} CAMPUS_GID=${CAMPUS_GID}" >&2; exit 1; }
RUN install -d -m 0700 -o "${CAMPUS_UID}" -g "${CAMPUS_GID}" /var/lib/campus-frappe
COPY frappe_extension /project/frappe_extension
COPY scripts/bootstrap.sh scripts/configure_site.py scripts/provision_m0.py /project/scripts/
COPY scripts/m1/configure_ticket_fields.py /project/scripts/m1/
COPY scripts/m2/setup_workflow.py /project/scripts/m2/
COPY backend/tickets/catalog.py /project/backend/tickets/catalog.py
USER frappe
