import os
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from datetime import datetime
import re

# Load environment variables from .env file
load_dotenv()

# Get the display name of a user from Confluence using the account ID
def get_user_display_name(account_id):
    base_url = os.getenv("CONFLUENCE_BASE_URL")
    username = os.getenv("CONFLUENCE_USER")
    api_token = os.getenv("CONFLUENCE_API_TOKEN")
    url = f"{base_url}/rest/api/user?accountId={account_id}"
    auth = (username, api_token)
    headers = {"Accept": "application/json"}

    try:
        res = requests.get(url, auth=auth, headers=headers)
        res.raise_for_status()
        return res.json().get("displayName", account_id)
    except Exception as e:
        print(f"Error fetching name for {account_id}: {e}")
        return account_id

# Get the list of team members from a Confluence page
def get_team_members():
    base_url = os.getenv("CONFLUENCE_BASE_URL")
    page_id = os.getenv("CONFLUENCE_MEMBERS_PAGE_ID")
    username = os.getenv("CONFLUENCE_USER")
    api_token = os.getenv("CONFLUENCE_API_TOKEN")

    url = f"{base_url}/rest/api/content/{page_id}?expand=body.storage"
    auth = (username, api_token)
    headers = {"Accept": "application/json"}

    try:
        res = requests.get(url, auth=auth, headers=headers)
        res.raise_for_status()
        html = res.json()["body"]["storage"]["value"]
        soup = BeautifulSoup(html, "html.parser")
        members = []

        # Find all user profile macros and extract account IDs
        for macro in soup.find_all("ac:structured-macro", {"ac:name": "profile"}):
            user_tag = macro.find("ri:user")
            if user_tag and user_tag.has_attr("ri:account-id"):
                account_id = user_tag["ri:account-id"]
                display_name = get_user_display_name(account_id)
                members.append(display_name)

        # Optional: filter out specific names (e.g. system accounts)
        members = [m for m in members if "GRANJA" not in m.upper()]
        return members

    except Exception as e:
        print("Error fetching Confluence team members:", e)
        return []

# Get holiday entries that fall within the sprint range
def get_short_holidays_in_sprint(sprint_start, sprint_end):
    base_url = os.getenv("CONFLUENCE_BASE_URL")
    page_id = os.getenv("CONFLUENCE_HOLIDAYS_PAGE_ID")
    username = os.getenv("CONFLUENCE_USER")
    api_token = os.getenv("CONFLUENCE_API_TOKEN")

    url = f"{base_url}/rest/api/content/{page_id}?expand=body.storage"
    auth = (username, api_token)
    headers = {"Accept": "application/json"}

    try:
        res = requests.get(url, auth=auth, headers=headers)
        res.raise_for_status()

        html = res.json()["body"]["storage"]["value"]
        soup = BeautifulSoup(html, "html.parser")
        tables = soup.find_all("table")

        if not tables:
            return []

        last_table = tables[-1]
        rows = last_table.find_all("tr")

        holidays = []
        sprint_start_dt = datetime.strptime(sprint_start, "%Y-%m-%d")
        sprint_end_dt = datetime.strptime(sprint_end, "%Y-%m-%d")
        current_year = sprint_start_dt.year

        # Extract holidays inside the sprint window
        for row in rows[1:]:
            cols = row.find_all("td")
            if len(cols) < 2:
                continue

            name = cols[0].text.strip()
            dates_text = cols[1].text.strip()

            for match in re.findall(r"\d{2}/\d{2}|\d{4}-\d{2}-\d{2}", dates_text):
                try:
                    if "-" in match:
                        date_obj = datetime.strptime(match, "%Y-%m-%d")
                    else:
                        date_obj = datetime.strptime(f"{match}/{current_year}", "%d/%m/%Y")

                    if sprint_start_dt <= date_obj <= sprint_end_dt:
                        holidays.append(f"{name}: 1 day(s) on {date_obj.strftime('%Y-%m-%d')}")
                except Exception as err:
                    print(f"Date conversion error: {match} | {err}")
                    continue

        return holidays

    except Exception as e:
        print("Error fetching holidays:", e)
        return []

# Fetch the goal for a specific sprint from Confluence
def get_sprint_goal_from_confluence(sprint_number=None):
    base_url = os.getenv("CONFLUENCE_BASE_URL")
    page_id = "4523458619"  # Hardcoded goal page ID
    username = os.getenv("CONFLUENCE_USER")
    api_token = os.getenv("CONFLUENCE_API_TOKEN")

    url = f"{base_url}/rest/api/content/{page_id}?expand=body.storage"
    auth = (username, api_token)
    headers = {"Accept": "application/json"}

    try:
        res = requests.get(url, auth=auth, headers=headers)
        res.raise_for_status()
        html = res.json()["body"]["storage"]["value"]
        soup = BeautifulSoup(html, "html.parser")

        tables = soup.find_all("table")
        if not tables:
            return "No sprint goal found."

        # Try to match the sprint number to first column
        if sprint_number:
            for table in tables:
                rows = table.find_all("tr")
                for row in rows:
                    cols = row.find_all(["td", "th"])
                    if len(cols) >= 2:
                        sprint_cell = cols[0].get_text(strip=True)
                        goal_cell = cols[1].get_text(strip=True)
                        if str(sprint_number) in sprint_cell:
                            return goal_cell if goal_cell else "No sprint goal found."

        # Fallback: look for "goal of the sprint"
        for table in tables:
            rows = table.find_all("tr")
            for row in rows:
                cols = row.find_all(["td", "th"])
                if len(cols) >= 2 and "goal of the sprint" in cols[0].get_text(strip=True).lower():
                    return cols[1].get_text(strip=True)

        return "No sprint goal found."
    except Exception as e:
        print("Error fetching sprint goal:", e)
        return "No sprint goal found."

# Get birthdays that fall within the sprint period
def get_birthdays_from_confluence(sprint_start: str, sprint_end: str):
    base_url = os.getenv("CONFLUENCE_BASE_URL")
    page_id = os.getenv("CONFLUENCE_BIRTHDAY_PAGE_ID")
    username = os.getenv("CONFLUENCE_USER")
    api_token = os.getenv("CONFLUENCE_API_TOKEN")

    url = f"{base_url}/rest/api/content/{page_id}?expand=body.storage"
    auth = (username, api_token)
    headers = {"Accept": "application/json"}

    try:
        res = requests.get(url, auth=auth, headers=headers)
        res.raise_for_status()
        html = res.json()["body"]["storage"]["value"]
        soup = BeautifulSoup(html, "html.parser")

        text = soup.get_text(separator="\n")
        lines = text.splitlines()

        sprint_start_dt = datetime.strptime(sprint_start, "%Y-%m-%d")
        sprint_end_dt = datetime.strptime(sprint_end, "%Y-%m-%d")
        current_year = sprint_start_dt.year

        birthdays = []

        # Extract valid birthday entries
        for line in lines:
            line = line.strip()
            if not line:
                continue

            match = re.search(r"(\d{2}/\d{2})", line)
            if match:
                date_str = match.group(1)
                try:
                    birthday_date = datetime.strptime(f"{date_str}/{current_year}", "%d/%m/%Y")
                    if sprint_start_dt <= birthday_date <= sprint_end_dt:
                        name = line.replace(date_str, "").strip()
                        birthdays.append(f"{name}: {date_str}")
                except:
                    continue

        return birthdays

    except Exception as e:
        print("Error fetching birthdays:", e)
        return []
