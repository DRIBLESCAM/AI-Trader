from agent import Agent


agent_names = [
    "Diogo",
    "Lil wegon",
    "Rafael",
    "Gabriel",
    "Lucas"
]

agents = []


for name in agent_names:

    agent = Agent(name=name)

    agent.specialty = "Trading"

    agents.append(agent)


print("5 agentes criados!")

for agent in agents:

    print(
        f"{agent.name} | "
        f"Especialidade: {agent.specialty}"
    )