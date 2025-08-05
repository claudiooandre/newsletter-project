import os
from jira import JIRA
from datetime import datetime
from collections import Counter, defaultdict
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Connect to Jira using credentials from environment
def connect_to_jira():
    server = os.getenv("JIRA_SERVER")
    user = os.getenv("JIRA_USER")
    api_token = os.getenv("JIRA_API_TOKEN")
    options = {"server": server}
    jira = JIRA(options=options, basic_auth=(user, api_token))
    return jira

# Get all tickets in a specific sprint
def get_sprint_tickets(jira, project_key, sprint_name):
    jql = f'project = {project_key} AND "Sprint" = "{sprint_name}"'
    return jira.search_issues(jql, maxResults=100)

# Get all RUN tickets for a team within an optional sprint date range
def get_run_tickets(jira, project_key, team_name, sprint_start=None, sprint_end=None):
    jql = f'project = "{project_key}" AND "Operational Team[Dropdown]" = "{team_name}"'
    if sprint_start and sprint_end:
        jql += f' AND created >= "{sprint_start}" AND created < "{sprint_end}"'
    return jira.search_issues(jql, maxResults=100)

# Try to get the Epic name from the issue
def get_epic_name(issue, jira):
    # From parent (e.g. subtask)
    if hasattr(issue.fields, "parent") and issue.fields.parent:
        try:
            epic_issue = jira.issue(issue.fields.parent.key)
            return f"{epic_issue.key} - {epic_issue.fields.summary}"
        except Exception:
            return issue.fields.parent.key

    # From customfield (depends on Jira config)
    if hasattr(issue.fields, "customfield_10008"):
        return getattr(issue.fields, "customfield_10008", "No Epic")

    return "No Epic"

# Group issues by Epic and summarize open/closed tickets
def summarize_projects(issues, jira):
    open_statuses = ["to do", "in progress", "open"]
    closed_statuses = ["done", "closed", "finished"]
    epics = defaultdict(lambda: {"open": [], "closed": []})

    for issue in issues:
        if issue.fields.issuetype.name.lower() == "epic":
            continue  # Skip Epics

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

# Generate a detailed list of all sprint-related project issues grouped by Epic
def generate_projects_content(project_key1, sprint_name, project_key2, team_name, sprint_start=None, sprint_end=None, projects_only=False):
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

# Count number of issues per status (excluding Epics)
def count_statuses(issues):
    status_counter = Counter()
    for issue in issues:
        if issue.fields.issuetype.name.lower() == "epic":
            continue
        status_counter[issue.fields.status.name] += 1
    return dict(status_counter)

# Extract key fields from a Jira ticket
def extract_ticket_info(issue):
    return {
        'key': issue.key,
        'summary': issue.fields.summary,
        'status': issue.fields.status.name,
        'assignee': issue.fields.assignee.displayName if issue.fields.assignee else 'Unassigned',
        'priority': issue.fields.priority.name if issue.fields.priority else 'None',
        'description': issue.fields.description or 'No description'
    }

# Get list of completed issues with descriptions (for achievements section)
def summarize_achievements(issues, jira):
    achievements = []
    for issue in issues:
        if issue.fields.status.name.lower() in ["done", "closed", "finished"]:
            summary = f"{issue.fields.summary}\nDescription:\n{issue.fields.description or 'No description.'}"
            achievements.append(summary.strip())
    return achievements

# Generate the final newsletter content: status tables or only achievements
def generate_newsletter_content(project_key1, sprint_name, project_key2, team_name, sprint_start=None, sprint_end=None, achievements_only=False):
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
