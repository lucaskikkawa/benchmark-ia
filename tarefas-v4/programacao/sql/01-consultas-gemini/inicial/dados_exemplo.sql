INSERT INTO cursos (id, nome, area) VALUES
  (1, 'Ciência da Computação', 'Exatas'),
  (2, 'Pedagogia', 'Humanas');

INSERT INTO alunos (id, nome, curso_id, ano_ingresso, status) VALUES
  (1, 'Ana Silva', 1, 2024, 'ativo'),
  (2, 'Bruno Costa', 1, 2024, 'evadido'),
  (3, 'Carla Dias', 2, 2024, 'ativo');

INSERT INTO disciplinas (id, codigo, nome, creditos) VALUES
  (1, 'MAT101', 'Cálculo I', 4),
  (2, 'INF101', 'Algoritmos', 2);

INSERT INTO matriculas (id, aluno_id, disciplina_id, semestre, nota, frequencia, status) VALUES
  (1, 1, 1, '2024.1', 8.0, 90.0, 'aprovado'),
  (2, 1, 2, '2024.2', 9.5, 95.0, 'aprovado'),
  (3, 2, 1, '2024.1', 4.0, 60.0, 'reprovado'),
  (4, 3, 2, '2024.1', NULL, 40.0, 'trancado');
