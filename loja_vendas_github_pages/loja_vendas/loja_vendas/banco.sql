CREATE DATABASE IF NOT EXISTS loja_vendas;
USE loja_vendas;

CREATE TABLE produtos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nome VARCHAR(100),
    descricao TEXT,
    preco DECIMAL(10,2),
    imagem VARCHAR(100)
);

INSERT INTO produtos (nome, descricao, preco, imagem) VALUES
('iPhone 15 Pro', 'Celular Apple 256GB', 8999.90, 'celular1.jpg'),
('Samsung Galaxy S23', 'Celular Samsung 128GB', 4500.00, 'celular2.jpg'),
('Perfume Árabe Oud Elite', 'Perfume importado com aroma intenso', 450.00, 'perfume1.jpg'),
('Perfume Importado Chanel', 'Fragrância sofisticada', 650.00, 'perfume2.jpg'),
('Trabalho Acadêmico Completo', 'Monografia ou TCC ABNT', 250.00, 'tcc1.jpg');
