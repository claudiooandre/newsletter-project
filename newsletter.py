from utils.connect_jira import generate_newsletter_content, generate_projects_content
from utils.connect_confluence import (
    get_team_members,
    get_short_holidays_in_sprint,
    get_birthdays_from_confluence,
    get_sprint_goal_from_confluence,
)
from dotenv import load_dotenv
from datetime import datetime, timedelta
import os
import re

# Calculate current sprint number and its start/end dates
def get_current_sprint(start_date_str="2023-12-04"):
    start_date = datetime.strptime(start_date_str, "%Y-%m-%d")
    today = datetime.today()
    days_since_start = (today - start_date).days
    sprint_number = (days_since_start // 14) + 1
    sprint_start = start_date + timedelta(days=(sprint_number - 1) * 14)
    sprint_end = sprint_start + timedelta(days=11)
    return sprint_number, sprint_start.strftime("%Y-%m-%d"), sprint_end.strftime("%Y-%m-%d")

# Convert list of holidays into an HTML table
def holidays_to_html_table(holidays):
    from collections import defaultdict
    from datetime import datetime, timedelta

    name_dates = defaultdict(list)
    for entry in holidays:
        parts = entry.split(":")
        name = parts[0].strip()
        right = parts[1].strip()
        if right.startswith("0.5 day(s)"):
            half = "(1/2)"
            date_str = right.split("on")[-1].strip().replace("-", "/")
        else:
            half = ""
            date_str = right.split("on")[-1].strip().replace("-", "/")
        name_dates[name].append((date_str, half))

    def merge_dates(dates):
        if not dates:
            return []
        date_objs = sorted((datetime.strptime(d, "%Y/%m/%d"), h) for d, h in dates)
        ranges = []
        start, start_half = date_objs[0]
        end, end_half = date_objs[0]
        for (d, h) in date_objs[1:]:
            if d == end + timedelta(days=1) and h == end_half:
                end = d
            else:
                if start == end:
                    ranges.append(f"{start.strftime('%Y/%m/%d')}{start_half}")
                else:
                    ranges.append(f"{start.strftime('%Y/%m/%d')}-{end.strftime('%Y/%m/%d')}{end_half}")
                start, start_half = d, h
                end, end_half = d, h
        if start == end:
            ranges.append(f"{start.strftime('%Y/%m/%d')}{start_half}")
        else:
            ranges.append(f"{start.strftime('%Y/%m/%d')}-{end.strftime('%Y/%m/%d')}{end_half}")
        return ranges

    table = "<table><thead><tr><th>Name</th><th>Date</th></tr></thead><tbody>"
    for name, dates in name_dates.items():
        merged = merge_dates(dates)
        table += f"<tr><td>{name}</td><td>{'; '.join(merged)}</td></tr>"
    table += "</tbody></table>"
    return table

# Convert markdown tables from status string to HTML tables
def parse_status_to_html_tables(sprint_status):
    tables = re.findall(r"\| Status \| Count \|[\s\S]+?(?=\n\n|$)", sprint_status)
    html_tables = []
    for table in tables:
        lines = [line.strip() for line in table.strip().splitlines() if "|" in line]
        if not lines:
            continue
        html = '<table><thead><tr>'
        headers = [h.strip() for h in lines[0].split("|")[1:-1]]
        for h in headers:
            html += f'<th>{h}</th>'
        html += '</tr></thead><tbody>'
        for row in lines[1:]:
            if set(row.replace('|', '').strip()) <= set('-'):
                continue  # skip separator line
            cols = [c.strip() for c in row.split("|")[1:-1]]
            html += '<tr>' + ''.join(f'<td>{c}</td>' for c in cols) + '</tr>'
        html += '</tbody></table><br>'
        html_tables.append(html)
    return html_tables

# Format sprint goals as an HTML bullet list
def format_sprint_goal_list(sprint_goal):
    # Use only ; and | as separators (avoid splitting by - or –)
    items = re.split(r";|\|", sprint_goal)
    items = [item.strip() for item in items if item.strip()]
    html = "<ul>"
    for item in items:
        html += f"<li>{item}</li>"
    html += "</ul>"
    return html

# Main logic to generate the newsletter and PDF
def main():
    load_dotenv()
    PROJECT_KEY1 = "ITOBS"
    PROJECT_KEY2 = "Operations Support"
    TEAM_NAME = "Dev Observability"

    # Get current sprint info
    sprint_number, sprint_start, sprint_end = get_current_sprint()
    sprint_name = str(sprint_number)
    today = datetime.now().strftime("%Y-%m-%d")

    sprint_start_jira = sprint_start.replace("-", "/")
    sprint_end_jira = sprint_end.replace("-", "/")

    # Fetch data from Confluence
    members = get_team_members()
    holidays = get_short_holidays_in_sprint(sprint_start, sprint_end)
    birthdays = get_birthdays_from_confluence(sprint_start, sprint_end)
    sprint_goal = get_sprint_goal_from_confluence(sprint_number)
    sprint_goal_html = format_sprint_goal_list(sprint_goal)

    # Fetch Jira achievements and project updates
    achievements = generate_newsletter_content(
        PROJECT_KEY1, sprint_name, PROJECT_KEY2, TEAM_NAME,
        sprint_start_jira, sprint_end_jira,
        achievements_only=True
    )

    projects = generate_projects_content(
        PROJECT_KEY1, sprint_name, PROJECT_KEY2, TEAM_NAME,
        sprint_start_jira, sprint_end_jira,
        projects_only=True
    )

    holidays_table = holidays_to_html_table(holidays)

    # Parse Jira status section
    sprint_status = generate_newsletter_content(
        PROJECT_KEY1, sprint_name, PROJECT_KEY2, TEAM_NAME,
        sprint_start_jira, sprint_end_jira
    )
    sprint_status_tables = parse_status_to_html_tables(sprint_status)

    # Load and render HTML template with data
    from jinja2 import Environment, FileSystemLoader
    import pdfkit

    env = Environment(loader=FileSystemLoader('templates'))
    template = env.get_template('newsletter_template.html')

    # Power BI image paths
    powerbi_imgs = [
        os.path.abspath("powerbi1.jpg"),
        os.path.abspath("powerbi2.jpg"),
        os.path.abspath("powerbi3.jpg"),
    ]

    html_out = template.render(
        sprint_number=sprint_number,
        today=today,
        sprint_goal=sprint_goal_html,
        members=members,
        birthdays=birthdays,
        holidays_table=holidays_table,
        achievements=achievements,
        projects=projects,
        sprint_status_table=sprint_status_tables[0] if len(sprint_status_tables) > 0 else "",
        run_status_table=sprint_status_tables[1] if len(sprint_status_tables) > 1 else "",
        powerbi_imgs=powerbi_imgs
    )

    # Save HTML output to file
    with open("newsletter.html", "w", encoding="utf-8") as f:
        f.write(html_out)

    # Convert HTML to PDF using wkhtmltopdf
    path_wkhtmltopdf = r"C:\Program Files\wkhtmltopdf\bin\wkhtmltopdf.exe"
    config = pdfkit.configuration(wkhtmltopdf=path_wkhtmltopdf)
    options = {
        'enable-local-file-access': None
    }
    pdfkit.from_string(html_out, "newsletter.pdf", configuration=config, options=options)

    print("Newsletter PDF generated successfully!")

    # send the email
    from utils.send_newsletter import send_newsletter_email
    send_newsletter_email(
         subject=f"Newsletter Sprint {sprint_number}",
         body="",
         to_emails=[os.getenv("NEWSLETTER_TO")],
         pdf_path="newsletter.pdf"
    )
    print("Newsletter sent by email with success!")

if __name__ == "__main__":
    main()
