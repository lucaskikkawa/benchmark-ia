def contar_janelas(instantes, janelas):
    return [sum(janela[0] <= t <= janela[1] for t in instantes) for janela in janelas]
