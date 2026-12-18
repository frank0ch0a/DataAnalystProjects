import requests

url = "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/teams"

response = requests.get(url, timeout=30)

print(response.status_code)
print(response.headers)
print(response.headers.get("Content-Type"))
payload = response.json()
sports = payload["sports"][0] 
leagues = sports['leagues']
league = leagues[0]
teams = league['teams']
#print(list(payload.keys()))
#print(len(payload["sports"]))
print(payload["sports"][0].keys())
print(type(teams[0]))
print(teams[0].keys())
print(teams[0]['team']['displayName'])
print(len(teams))