import os
from jira import JIRA
from datetime import datetime
from collections import Counter, defaultdict
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

def connect_to_jira():
    # Connect to Jira using server, user, and API token from environment variables
    server = os.getenv("JIRA_SERVER")
    user = os.getenv("JIRA_USER")
    api_token = os.getenv("JIRA_API_TOKEN")
    options = {"server": server}
    jira = JIRA(options=options, basic_auth=(user, api_token))
    return jira

def get_sprint_tickets(jira, project_key, sprint_name):
    # Search for tickets in a sprint using JQL (Jira Query Language)
    jql = f'project = {project_key} AND "Sprint" = "{sprint_name}"'
    return jira.search_issues(jql, maxResults=100)

def get_run_tickets(jira, project_key, team_name, sprint_start=None, sprint_end=None):
    # Search for RUN tickets (not in sprint), with optional date filters
    jql = f'project = "{project_key}" AND "Operational Team[Dropdown]" = "{team_name}"'
    if sprint_start and sprint_end:
        jql += f' AND created >= "{sprint_start}" AND created < "{sprint_end}"'
    return jira.search_issues(jql, maxResults=100)

def get_epic_name(issue, jira):
    # Try to get the Epic name from the parent field or from a customfield
    # Returns the Epic key and summary if possible, otherwise 'No Epic'
    if hasattr(issue.fields, "parent") and issue.fields.parent:
        try:
            epic_issue = jira.issue(issue.fields.parent.key)
            return f"{epic_issue.key} - {epic_issue.fields.summary}"
        except Exception:
            return issue.fields.parent.key
    if hasattr(issue.fields, "customfield_10008"):
        return getattr(issue.fields, "customfield_10008", "No Epic")
    return "No Epic"

def summarize_projects(issues, jira):
    # Only include issues that are not Epics
    open_statuses = ["to do", "in progress", "open"]
    closed_statuses = ["done", "closed", "finished"]

    epics = defaultdict(lambda: {"open": [], "closed": []})

    for issue in issues:
        # Skip if issue is an Epic
        if issue.fields.issuetype.name.lower() == "epic":
            continue
        epic = get_epic_name(issue, jira)
        summary = issue.fields.summary
        status = issue.fields.status.name
        status_lower = status.lower()
        line = f"- {summary} | Status: {status}"
        if status_lower in closed_statuses:
            epics[epic]["closed"].append(line)
        else:
            epics[epic]["open"].append(line)

    result = []
    for epic, tasks in epics.items():
        result.append(f"\nEpic: {epic}")
        if tasks["open"]:
            result.append("  Open:")
            result.extend([f"    {t}" for t in tasks["open"]])
        if tasks["closed"]:
            result.append("  Closed:")
            result.extend([f"    {t}" for t in tasks["closed"]])
    return result

def generate_projects_content(project_key1, sprint_name, project_key2, team_name, sprint_start=None, sprint_end=None, projects_only=False):
    # Generate a summary of all sprint issues grouped by Epic
    # If projects_only is True, returns only the grouped list
    jira = connect_to_jira()
    sprint_issues = get_sprint_tickets(jira, project_key1, sprint_name)
    run_issues = get_run_tickets(jira, project_key2, team_name, sprint_start, sprint_end)

    if projects_only:
        projects = summarize_projects(sprint_issues, jira)
        return "\n".join(projects) if projects else ""

    content = "Sprint Ticket Statuses:\n"
    for status, count in count_statuses(sprint_issues).items():
        content += f"- {status}: {count}\n"

    content += "\nRUN Ticket Statuses:\n"
    for status, count in count_statuses(run_issues).items():
        content += f"- {status}: {count}\n"

    return content

def count_statuses(issues):
    # Count how many tasks/subtasks are in each status, ignoring Epics
    status_counter = Counter()
    for issue in issues:
        issue_type = issue.fields.issuetype.name.lower()
        if issue_type == "epic":
            continue  # Ignore Epics
        status_counter[issue.fields.status.name] += 1
    return dict(status_counter)

def extract_ticket_info(issue):
    # Extract main info from a Jira ticket
    return {
        'key': issue.key,
        'summary': issue.fields.summary,
        'status': issue.fields.status.name,
        'assignee': issue.fields.assignee.displayName if issue.fields.assignee else 'Unassigned',
        'priority': issue.fields.priority.name if issue.fields.priority else 'None',
        'description': issue.fields.description or 'No description'
    }

def summarize_achievements(issues, jira):
    # List achievements (closed/done/finished issues) with summary and description
    achievements = []
    for issue in issues:
        if issue.fields.status.name.lower() in ["done", "closed", "finished"]:
            summary = f"{issue.fields.summary}\nDescription:\n{issue.fields.description or 'No description.'}"
            achievements.append(summary.strip())
    return achievements

def generate_newsletter_content(project_key1, sprint_name, project_key2, team_name, sprint_start=None, sprint_end=None, achievements_only=False):
    # Generate the main newsletter content, optionally only achievements
    jira = connect_to_jira()
    sprint_issues = get_sprint_tickets(jira, project_key1, sprint_name)
    run_issues = get_run_tickets(jira, project_key2, team_name, sprint_start, sprint_end)

    if achievements_only:
        achievements = summarize_achievements(sprint_issues, jira)
        return "\n\n".join(achievements) if achievements else ""

    content = "=== Sprint Ticket Status ===\n"
    content += "| Status | Count |\n|--------|-------|\n"
    for status, count in count_statuses(sprint_issues).items():
        content += f"| {status} | {count} |\n"

    content += "\n=== RUN Ticket Status ===\n"
    content += "| Status | Count |\n|--------|-------|\n"
    for status, count in count_statuses(run_issues).items():
        content += f"| {status} | {count} |\n"

    return content