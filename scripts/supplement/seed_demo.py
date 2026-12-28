"""Repeatable fictional reviewer scenario through the normal authenticated API."""
from uuid import NAMESPACE_URL, uuid5
from live_http import ORIGIN, login

student,other,staff,support = (login(name) for name in ("student01","student02","staff01","support01"))


def command(client, method, path, label, data):
    headers={"Origin":ORIGIN, "X-CSRFToken":client.cookies["csrftoken"],
             "Idempotency-Key":str(uuid5(NAMESPACE_URL,"campus-reviewer-fixture/"+label))}
    response=client.request(method,ORIGIN+"/api/"+path,json=data,headers=headers,timeout=30)
    assert response.status_code in (200,201), (path, response.status_code)
    return response.json()


def ticket(client,account,label,title,category,subtype):
    return command(client,"POST","tickets/",label,{"title":title,"category":category,"subcategory":subtype,
        "description":title+". Observed on the fictional training campus.", "requester_email":account+"@example.com"})["id"]


a=ticket(student,"student01","exam-503","Exam portal returns 503 in the morning session","Academic Systems","Examination portal")
ticket(other,"student02","exam-login","The examination sign-in page shows 503","Academic Systems","Examination portal")
ticket(staff,"staff01","wifi","West library wireless is unavailable","Campus Network","Wi-Fi")
b=ticket(student,"student01","login","Fictional campus account cannot sign in","Accounts & Access","Sign-in")
for name,ident,target,revision in [("exam-start",a,"In Progress",1),("login-start",b,"In Progress",1),("login-end",b,"Resolved",2)]:
    command(support,"PATCH",f"tickets/{ident}/status/",name,{"status":target,"expected_revision":revision,
        "resolution_note":"Fictional account access restored." if target=="Resolved" else ""})
for published in (False,True):
    label="notice-"+str(published)
    values={"kind":"Notice","headline":"Training campus "+("service window" if published else "draft update"),
            "body":"Scheduled work on the fictional campus portal.","audience":"All","notice_type":"Maintenance"}
    entry=command(support,"POST","support/publications/",label,{"action":"save","expected_revision":0,"values":values})
    if published:
        command(support,"PATCH",f"support/publications/{entry['id']}/",label+"-publish",{
            "action":"publish","confirmed":True,"expected_revision":1,"values":values})
print("Reviewer fixture ready: four private reports, three ticket states, one draft and one published notice.")
