from live_http import login, send

support, student = login("support01"), login("student01")
for path in ("support/dashboard/", "support/queue/", "support/tickets/"):
    send(student,"GET",path,403)
counts=send(support,"GET","support/dashboard/")
assert counts["open_tickets"] > 0 and counts["incidents"] > 0 and counts["timezone"]=="Asia/Kolkata"
assert send(support,"POST","support/refresh/",data={})["refreshed"] > 0
page=send(support,"GET","support/queue/?page_size=5")["items"]
next_page=send(support,"GET","support/queue/?page_size=5&page=2")["items"]
assert len(page)==5 and not ({(r["id"],r["kind"]) for r in page} & {(r["id"],r["kind"]) for r in next_page})
bands={b:i for i,b in enumerate([None,"Low","Medium","High","Urgent"])}
def order(row):
    return (-bands[row["priority"]], -(row["raw_score"] or 0), row["opened"],row["id"],row["kind"])
assert page+next_page==sorted(page+next_page,key=order)
for r in page+next_page:
    assert r["kind"] != "ticket" or not r["incident"]
urgent_count, page_number = 0, 1
while True:
    urgent_page = send(support, "GET", f"support/queue/?priority=Urgent&page_size=100&page={page_number}")
    assert all(row["priority"] == "Urgent" for row in urgent_page["items"])
    urgent_count += len(urgent_page["items"])
    if not urgent_page["has_more"]:
        break
    page_number += 1
assert send(support, "GET", "support/dashboard/")["urgent_work"] == urgent_count
print("Live dashboard counts, bounded refresh, global order across two pages, urgent queue total and requester denial passed.")
