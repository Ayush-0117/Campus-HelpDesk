CATEGORIES = {
    "Academic Systems": ("Examination portal", "Student portal", "Learning platform", "Course registration", "Grades and transcripts", "Attendance", "Other"),
    "Campus Network": ("Wi-Fi", "Wired network", "Guest access", "VPN", "Slow connection", "Network outage", "Internet connectivity", "Other"),
    "Accounts & Access": ("Sign-in", "Password reset", "Multi-factor authentication", "Locked account", "Permissions", "Account activation", "Other"),
    "Email & Collaboration": ("Campus email", "Calendar", "Video meetings", "Shared documents", "Teams and channels", "Mailing lists", "Other"),
    "Library Systems": ("Library catalog", "Digital resources", "Borrowing portal", "Remote access", "Study room booking", "Library account", "Other"),
    "Fees & Payments": ("Payment failure", "Missing receipt", "Balance mismatch", "Refund status", "Scholarship portal", "Fee statement", "Other"),
    "Hostel & Residence": ("Room allocation portal", "Residence access", "Maintenance portal", "Mess portal", "Visitor registration", "Residence payments", "Other"),
    "Labs & Devices": ("Lab workstation", "Printing", "Software license", "Device setup", "Classroom display", "Equipment booking", "Lab applications", "Shared services", "Other"),
    "Campus Services": ("Transport portal", "Campus ID", "Appointments", "Event registration", "Service booking", "Campus mobile app", "Other"),
    "Accessibility": ("Screen reader support", "Keyboard access", "Text or contrast", "Captions", "Accessible documents", "Form accessibility", "Other"),
    "Software": ("Installation", "Application crash", "Licensing", "Updates", "Compatibility", "Configuration", "Other"),
    "Administrative Systems": ("Attendance", "Fees", "Staff portal", "Payroll portal", "Admissions", "Records", "Other"),
    "Other": ("Access problem", "Error message", "Incorrect information", "Service unavailable", "Broken feature", "Other"),
}
STATUSES = ("Open", "In Progress", "Resolved")

OWNER = "custom_campus_requester_uuid"
SUBMISSION = "custom_campus_submission_key"
DIGEST = "custom_campus_payload_digest"
SUBCATEGORY = "custom_campus_subcategory"
LOCATION = "custom_campus_location"
OTHER_CATEGORY = "custom_campus_other_category"
REVISION = "custom_campus_revision"
INCIDENT = "custom_campus_incident"


FOLLOW_UP = "custom_campus_follow_up_of"
CATEGORY_KEYS = {"Academic Systems": "academic_systems", "Campus Network": "network",
                 "Accounts & Access": "authentication", "Labs & Devices": "laboratory_systems"}


def catalog_key(label):
    return CATEGORY_KEYS.get(label, label.lower().replace(" & ", " ").replace("-", " ").replace(" ", "_"))
