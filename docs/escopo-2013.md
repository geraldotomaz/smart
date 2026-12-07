> Documento de escopo original (2013), convertido de PDF para Markdown. O conteúdo foi mantido;
> apenas a formatação e alguns erros de digitação foram corrigidos.

# Escopo - Sistema Tutor Inteligente (STI)

## Visão Geral

Disponibilizar um sistema que interaja com o usuário, para ser utilizado como uma ferramenta de ensino. Seu objetivo é a melhoria na transmissão do conhecimento on-line, tendo uma interface intuitiva.

## Especificações

- Compreender, a partir de uma pesquisa, as principais dificuldades encontradas pelo usuário.
- Disponibilizar uma ferramenta que represente o conhecimento de forma inteligente, simulando o comportamento humano e de fácil customização. Dando ao usuário a impressão de estar interagindo de fato com um agente de ensino.
- Trabalhar com a cognição do usuário, envolvendo-o no conteúdo em questão e estimulando a aprendizagem.
- Facilitar a transição do conhecimento do conteúdo para o usuário.
- Representar o conteúdo de forma dinâmica e não sequencial.

## Justificativa e benefícios

Esse sistema faz a ponte no processo de aquisição de conhecimento, no qual existem limitações na transição e representação do conhecimento, onde o mesmo se encontra pré-estabelecido e estático.

O Tutor Inteligente contribui como um suporte ao processo de ensino e aprendizagem, disponibilizando uma ferramenta poderosa de fácil compreensão.

As repostas dadas pelo Tutor Inteligente serão simultâneas, conforme forem solicitadas pelo aluno em caso de dúvida, fazendo com que ele não saia do ambiente de pesquisa para fazer buscas ou esperar o feedback de terceiros.

Pode ser customizado, não tem limitações no conhecimento. Trabalha em qualquer domínio em questão.

Por ser um sistema dinâmico, existe o benefício de trabalhar com resolução de problemas, buscando a melhor solução possível e representado o conhecimento de forma inteligente.

O diferencial deste sistema é a forma como trabalha as informações e interage com o aluno. O sistema é mutável, capaz por si próprio, adquirir o conhecimento. São técnicas que representam o conhecimento simulando a inteligência humana, onde o que parece surreal é possível e viável utilizando as técnicas de Redes Neurais e Lógica Fuzzy.

## Objetivo

- Auxiliar usuários no aprendizado de qualquer disciplina/assunto buscando conteúdo previamente publicado em sites da web “certificados” e de confiança para evitar que alguma informação incorreta seja passada ao usuário.
- O sistema deverá ser inicialmente free, com módulos mais elaborados e opções mais sofisticadas em uma futura versão paga.
- Ter uma base de dados própria, visando agilizar a busca pelo que for perguntado pelo usuário.
- Atender não somente a um segmento.
- Os usuários poderão fazer um cadastro no sistema para desfrutar de certos benefícios como a geração de um relatório de desempenho.
- Acompanhar o usuário até que sua duvida seja respondida (se a resposta não estiver na base).
- Estimular o aluno a interagir com o conteúdo de aprendizagem de forma dinâmica.

## Formulação do Problema

Com intuito de aprimorar o conhecimento do usuário, esse sistema torna-se viável na busca por informações mais precisas. A princípio, tem-se a necessidade de definir a inteligência do sistema, o que nesse projeto é o diferencial. O sistema tem por fundamento representar o conhecimento de forma compreensível para o usuário.

A representação do conhecimento através de um problema proposto - dúvida recorrente ao domínio em questão - faz com que o conteúdo seja melhor explorado. Sendo assim, podemos apontar os elementos cruciais que envolvem esse projeto, para pesquisa e desenvolvimento, tais como:

- Informações soltas e inconsistentes
- Falta de interatividade com conteúdo
- Perda de foco, tendo a necessidade de buscas em varias fontes na web.

## 1 - Metodologia de Pesquisa

A complexidade desse projeto exige um planejamento minucioso, metas bem definidas. Além de um detalhamento mais profundo das necessidades que levam à implementação do sistema, de forma que suas funcionalidades atendam aquilo que foi definido.

Em outras palavras, para um embasamento teórico e prático, ter o entendimento do processo na visão dos atores envolvidos no que está em funcionamento hoje, é de extrema importância.

Seguindo essa linha de raciocínio, uma pesquisa qualitativa e quantitativa dará mais precisão aos problemas que o sistema atenderá. Levando em consideração que teremos opiniões e informações que poderão ser traduzidas em números ou descrição do mundo real.

### 1.1 - O que é um STI

Este projeto esta fundamentado em cima do conceito de Sistema Tutor Inteligente (STI). Existem inúmeras definições de autores sobre esse sistema. Sendo a de WENGER, E. mais condizente com o projeto proposto, descrita abaixo:

> “Os Sistemas Tutores Inteligentes são sistemas instrucionais baseados em computador com modelos de conteúdo instrucional que especificam ‘que’ ensinar, e estratégias de ensino que especificam ‘como’ ensinar”

Na definição de um STI devemos levar em conta a necessidade da inteligência desse sistema. Para isso são usadas técnicas de Inteligência Artificial e conceitos Agentes.

Segundo Jonassen, um STI deve passar em três testes antes de ser considerado inteligente:

1. Conteúdo do tema ou especialidade deve ser codificado de modo que o sistema possa acessar as informações, fazer inferências ou resolver problemas.
2. Sistema deve ser capaz de avaliar a aquisição deste conhecimento pelo aluno.
3. As estratégias tutoriais devem ser projetadas para reduzir a discrepância entre o conhecimento do especialista e o conhecimento do aluno.

### 1.2 - Arquitetura Básica de um STI

O principal objetivo dos STIs é atender a necessidade de forma diferenciada para cada aluno, com estratégia e modelos bem definidos. Proporcionando a ideia de estar interagindo com o professor humano. A Arquitetura Básica do STI tem quatro Módulos:

- **Modulo Aluno** - estão armazenadas modelos as características individuais do aluno.
- **Modulo Tutor** - possui o conhecimento sobre as estratégias e táticas para selecioná-las em função das características do aluno (representadas no modulo do aluno).
- **Modulo Domínio** - detêm o conhecimento sobre a matéria no formato de regras de produção, estereótipos, etc.
- **Modulo Interface** - intermedia a interação entre o tutor e o aluno.

![Arquitetura básica de um STI](img/arquitetura-basica-sti.png)

### 1.3 - Arquitetura do Projeto

Este projeto abrange toda arquitetura básica de um STI, propondo outras funcionalidades e otimização no processo de aquisição de conhecimento do aluno e auxilio ao tutor definindo a melhor forma de passar o conhecimento para o aluno, fazendo a interação com conteúdo didático.

Será adicionado na arquitetura básica duas bases de dados e um conjunto de regras pedagógicas que disponibiliza uma base solida de objetos de ensino para o modulo tutor nas estratégias e táticas para tomar decisão sobre qual a melhor solução para auxiliar um determinado aluno ou um nicho com as mesma dificuldade.

O Módulo Domínio recebera uma base de conhecimento e um motor de busca que usara o Google como uma fonte inesgotável de informação trazendo dados para base de dados. Esses dados então serão tratados, categorizados passando por um conjunto de regras.

O Módulo Aluno terá uma base de modelos, onde terão dados relevantes sobre um aluno individual ou um grupo. Além desse dados, esta base contara com o histórico do aluno. A partir desses dados, o modulo tutor saberá qual a melhor estratégia devera ser tomada para um determinado problema.

![Arquitetura do projeto](img/arquitetura-projeto.png)

### 1.4 - Detalhamento do Projeto

Nesta secção será descrito como o sistema funcionara e o comportamento dos modulos.

#### 1.4.1 - Modulo Interface

Fara toda interação com o aluno e tutor, tendo apenas uma caixa de dialogo para receber informações que o aluno informar e exibindo a resposta solicitada. Essa resposta será trabalha no modulo tutor.

#### 1.4.2 - Modulo Tutor

O modulo mais complexo, trata cada aluno de acordo com o seu problema. Troca informações com todos os módulos a fim de mostrar a melhor solução. Depois receber a pergunta do aluno, o tutor consulta o modulo aluno, qual a classificação dele para saber onde ele se encaixa, solicita ao domínio, uma busca na base de conhecimento e retorna a com a resposta solicitada.

#### 1.4.3 - Modulo Domínio

- Modulo Aluno
- Regras Pedagógicas
- Base de Modelos de Alunos
- Base de Conhecimento (Cloud)

## Funcionalidades

A princípio têm-se 13 funcionalidades que farão parte deste sistema. Podendo ser alterados ou acrescidos, passando por uma avaliação. Uma descrição breve de cada funcionalidade abaixo:

- Busca em base externa
- Chat de interação usuário x máquina
- Armazenamento de informações do usuário cadastrado
- Área de Cadastro de usuários
- Área de Login para usuários cadastrados
- Preenchimento da Base de conhecimento
- Busca em base interna
- Formulação de respostas
- Pesquisa de satisfação
- Log de erros

## Conclusão

Em tempo, esse projeto tem propósito acadêmico. Mas que futuramente poderá ser utilizado como uma ferramenta da Educação online.

## Representação

Existem ferramentas com algumas características parecidas com ao desse sistema. Conhecido com chatterbot, o robô ED é o que mais se aproxima da nossa proposta.

Para uma visualização melhor da ideia, acesse o link abaixo:

http://www.ed.conpet.gov.br/br/converse.php

## Bibliografia

- Rezende, Solange Oliveira. *Sistemas Inteligentes: Fundamentos e Aplicações.*
- Gavidia, Jorge J.Z & Andrade, Leila C.V. *Sistemas Tutores Inteligentes*, Trabalho de conclusão da disciplina Inteligência Artificial do Programa de Pós-Graduação da COPPE Sistemas da Universidade Federal do Rio de Janeiro.
- WENGER, E. *Artificial Intelligence and Tutoring Systems: Computational and Cognitive Approaches to the Communications of Knowledge.* Los Altos, CA: Morgan Kaufmann Publishers.
- JONASSEN, D.H., WANG, S., “The Physics Tutor: Integrating Hypertext and Expert Systems”, *Journal of Educational Technology Systems*, Vol. 22(1), pp. 19-28, 1993.
