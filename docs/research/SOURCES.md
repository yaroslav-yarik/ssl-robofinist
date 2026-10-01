# Источники исследования

Проверены 30.09.2026. Точные commit-ссылки на сохранённые исходники; материалы в references/ — справочные, не реализация команды.

- Российские правила divC: [репозиторий](https://github.com/SPbUnited/ssl-div-c-rules/tree/7254f8c895fc25e14f138734cb636457048c51d1); [PDF](https://spbunited.github.io/ssl-div-c-rules/sslrules.pdf).
- Международные правила: [официальная страница](https://ssl.robocup.org/rules/), [HTML](https://robocup-ssl.github.io/ssl-rules/sslrules.html).
- TIGERs ETDP 2025: [передачи](https://ssl.robocup.org/wp-content/uploads/2025/04/2025_ETDP_TIGERs-Mannheim.pdf).
- RoboTeam Twente: [архитектура AI](https://wiki.roboteamtwente.nl/technical/ai/start).
- ZJUNlict: [Champion Team Paper 2019](https://arxiv.org/abs/1909.07717).

## Выборочно прочитанный код

- TIGERs-Mannheim/Sumatra: [modules/moduli-ai/src/main/java/edu/tigers/sumatra/ai/metis/pass/PassGenerator.java](https://github.com/TIGERs-Mannheim/Sumatra/blob/496376d77d9e208736257f4410ad1dd5ca9cf72d/modules/moduli-ai/src/main/java/edu/tigers/sumatra/ai/metis/pass/PassGenerator.java).
- TIGERs-Mannheim/Sumatra: [modules/moduli-ai/src/main/java/edu/tigers/sumatra/ai/metis/pass/PassRatingCalc.java](https://github.com/TIGERs-Mannheim/Sumatra/blob/496376d77d9e208736257f4410ad1dd5ca9cf72d/modules/moduli-ai/src/main/java/edu/tigers/sumatra/ai/metis/pass/PassRatingCalc.java).
- TIGERs-Mannheim/Sumatra: [modules/moduli-ai/src/main/java/edu/tigers/sumatra/ai/metis/pass/rating/PassInterceptionMovingRobotRater.java](https://github.com/TIGERs-Mannheim/Sumatra/blob/496376d77d9e208736257f4410ad1dd5ca9cf72d/modules/moduli-ai/src/main/java/edu/tigers/sumatra/ai/metis/pass/rating/PassInterceptionMovingRobotRater.java).
- TIGERs-Mannheim/Sumatra: [modules/moduli-ai/src/main/java/edu/tigers/sumatra/ai/metis/defense/DesiredDefendersCalc.java](https://github.com/TIGERs-Mannheim/Sumatra/blob/496376d77d9e208736257f4410ad1dd5ca9cf72d/modules/moduli-ai/src/main/java/edu/tigers/sumatra/ai/metis/defense/DesiredDefendersCalc.java).
- robotics-erlangen/framework: [strategy/typescript/glados/agent/defender/default.ts](https://github.com/robotics-erlangen/framework/blob/38563d11879b4b8dd4ee8009b1d49cc88fae8abf/strategy/typescript/glados/agent/defender/default.ts).
- robotics-erlangen/framework: [strategy/typescript/glados/task/defender/interceptpass.ts](https://github.com/robotics-erlangen/framework/blob/38563d11879b4b8dd4ee8009b1d49cc88fae8abf/strategy/typescript/glados/task/defender/interceptpass.ts).
- robotics-erlangen/framework: [strategy/typescript/glados/agent/keeper.ts](https://github.com/robotics-erlangen/framework/blob/38563d11879b4b8dd4ee8009b1d49cc88fae8abf/strategy/typescript/glados/agent/keeper.ts).
- robotics-erlangen/framework: [README.md](https://github.com/robotics-erlangen/framework/blob/38563d11879b4b8dd4ee8009b1d49cc88fae8abf/README.md).
- RoboTeamTwente/roboteam_ai: [src/stp/plays/defensive/DefendShot.cpp](https://github.com/RoboTeamTwente/roboteam_ai/blob/231fd3b359600f0922ffb5562365d860fc218d6f/src/stp/plays/defensive/DefendShot.cpp).
- RoboTeamTwente/roboteam_ai: [src/stp/plays/defensive/DefendPass.cpp](https://github.com/RoboTeamTwente/roboteam_ai/blob/231fd3b359600f0922ffb5562365d860fc218d6f/src/stp/plays/defensive/DefendPass.cpp).
- RoboTeamTwente/roboteam_ai: [src/stp/plays/offensive/Attack.cpp](https://github.com/RoboTeamTwente/roboteam_ai/blob/231fd3b359600f0922ffb5562365d860fc218d6f/src/stp/plays/offensive/Attack.cpp).
- RoboTeamTwente/roboteam_ai: [src/stp/Play.cpp](https://github.com/RoboTeamTwente/roboteam_ai/blob/231fd3b359600f0922ffb5562365d860fc218d6f/src/stp/Play.cpp).

## GameController для стенда (реализация 30.09.2026)

Официальный https://github.com/RoboCup-SSL/ssl-game-controller, справочная копия commit `6eda2fc6df96ab21a79533bec292728d1f7a889a`. Docker `robocupssl/ssl-game-controller` digest `sha256:2687e35187dd40620affb86264d9fcf520296e2d5791d88f0ee236dac0a508d2`. API `/api/control`, структуры Input/Change/Command из официальных proto. Конфигурация divC проекта использует DIV_B с изменёнными параметрами; это ручной тренировочный профиль, не upstream DIV_C и не доказанное автоматическое судейство.
