class ErroHttp(Exception):
    """Erro que vira resposta JSON com o status indicado."""

    def __init__(self, status: int, mensagem: str):
        super().__init__(mensagem)
        self.status = status
        self.mensagem = mensagem
