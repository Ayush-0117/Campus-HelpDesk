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
filt=send(support,"GET","support/queue/?priority=Urgent")["items"]
assert all(r["priority"]=="Urgent" for r in filt)
print("Live dashboard counts, bounded refresh, global order across two pages, priority filter and requester denial passed.")
