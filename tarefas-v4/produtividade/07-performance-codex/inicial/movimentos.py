def contar_janelas(instantes, janelas):
    return [sum(inicio <= t <= fim for t in instantes) for inicio, fim in janelas]
