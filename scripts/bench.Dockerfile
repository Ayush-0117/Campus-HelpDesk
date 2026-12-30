FROM docker.io/frappe/bench:v5.32.0@sha256:203c1695eed7a3da6fc5f91094cb6b7d77d74c3d8f6b193917a5afba8b4adf51
USER root
RUN install -d -m 0700 -o frappe /var/lib/campus-frappe
COPY frappe_extension /project/frappe_extension
COPY scripts/bootstrap.sh scripts/configure_site.py scripts/provision_m0.py /project/scripts/
COPY scripts/m1/configure_ticket_fields.py /project/scripts/m1/
COPY scripts/m2/setup_workflow.py /project/scripts/m2/
COPY backend/tickets/catalog.py /project/backend/tickets/catalog.py
USER frappe
