# 战役及关卡名称复核

本轮主代理逐项核对 `scenario_data` 剩余216条名称（5个战役名、211个关卡名），逐条定位关卡 main.yml，联查同名目标、地名和明确关联简报。保留213条、修订3条，无新增存疑。分片见 [R_scenario_titles_01](../reviews/R_scenario_titles_01.jsonl)。

- 7167 Christmas Chir → 奇尔河圣诞攻势：7920明确圣诞节沿奇尔河发动进攻。
- 7306 Roads from Rome → 由罗马北进：关卡 pursuit_north_of_rome 及7447、7579明示向北追击。
- 7326 Across the Scandes → 穿越斯堪的纳维亚山脉：Scandes 是该山脉名称，关卡简报7455所述挪威、瑞典战事吻合。[乌普萨拉大学地理资料](https://www.uu.se/download/18.58b4b52318eeff6cc4c5090e/1713781048585/Rural%20Development%20and%20Land%20Use.pdf#page=70)。

既有行动代号和目标同名联动按证据保留，不人为增加所有标题的行动后缀。日期已由先前分片全部复核，本次名称分片验收后该模块英文分支全部有复核或确认记录。候选包仍为上次交付，未达集中合并节点不刷新主文件。
