-- Cria a tabela antes da primeira conexão simultânea das réplicas do jogo.
CREATE TABLE IF NOT EXISTS game (
    game_id TEXT PRIMARY KEY,
    password TEXT,
    attempts INTEGER
);
