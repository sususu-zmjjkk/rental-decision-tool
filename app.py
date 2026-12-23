# app.py
"""
信息渠道、隐形交易成本对高校应届毕业生租房决策偏差的影响研究
轻量化决策评估工具 v1.5 修复radio元组报错 + 对比累加bug
更新：
1. 修复 radio 返回元组导致的 TypeError
2. 增加【评估新房源】按钮，清空当前评估缓存，对比列表保留
3. 加入对比使用回调 + rerun，保证稳定追加
4. Part I 开头录入房源昵称，贯穿整套评估流程
5. Part 2 通勤改造：不再手动填折算金额，区分通勤车费(计入成本)、通勤时长(单独展示参考)
6. 保留各模块底部下一步跳转按钮
7. 修复综合总评 medium_flag 逻辑：高风险不再仅由信任分<40触发，任一🔴级偏差风险，或隐性成本倍数>1.3且存在⚠/🔴级偏差，均可触发高风险
运行命令: python -m streamlit run app.py
"""
import streamlit as st
import pandas as pd
import json
from io import StringIO

# ===================== 页面基础配置 =====================
st.set_page_config(
    page_title="大学生租房决策评估工具",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ===================== 页面名称常量 =====================
P_HOME = "🏠 首页说明"
P1 = "⭐Part I｜渠道与房源可信度评分卡"
P2 = "💰Part II｜首年隐性成本计算器"
P3 = "🧠Part III｜决策偏差自查"
P4 = "📄 Part IV｜自动生成房源综合评估报告"
P_COMPARE = "⚖️房源对比"
P5 = "📤导出本次全部评估记录"
P6 = "ℹ关于本研究工具"

PAGES = [P_HOME, P1, P2, P3, P4, P_COMPARE, P5, P6]

# ===================== session_state 初始化 =====================
if "score_card" not in st.session_state:
    st.session_state.score_card = {}
if "cost_input" not in st.session_state:
    st.session_state.cost_input = {}
if "bias_answer" not in st.session_state:
    st.session_state.bias_answer = {}
if "house_name" not in st.session_state:
    st.session_state.house_name = ""
# 对比列表：只第一次初始化，永远不会自动清空！
if "compare_list" not in st.session_state:
    st.session_state.compare_list = []

if "menu_nav" not in st.session_state:
    st.session_state.menu_nav = P_HOME

# ===================== 工具函数 =====================
def goto(page):
    st.session_state.menu_nav = page

def next_step_button(target_page, label, note=None):
    st.write("")
    st.divider()
    if note:
        st.caption(note)
    st.button(label, on_click=goto, args=(target_page,))

def add_house_to_compare(house_data):
    st.session_state.compare_list.append(house_data)

def start_new_house():
    # 只清空当前正在评估的房源数据，对比列表不动！
    st.session_state.score_card = {}
    st.session_state.cost_input = {}
    st.session_state.bias_answer = {}
    st.session_state.house_name = ""

# ===================== 评分卡配置 =====================
SCORE_ITEMS = [
    {"id":"s1","name":"发布主体资质是否完整披露(房东/中介/二房东身份)","weight":2},
    {"id":"s2","name":"挂牌标价是否明确，无模糊“价格面议”","weight":2},
    {"id":"s3","name":"线上挂牌图片和实地房屋情况一致性","weight":2},
    {"id":"s4","name":"所有收费项目提前书面列明，无口头收费","weight":2},
    {"id":"s5","name":"中介费金额、计算方式书面写明","weight":2},
    {"id":"s6","name":"押金退还条件、扣款规则书面写明","weight":2},
    {"id":"s7","name":"押金是否支持第三方资金托管","weight":2},
    {"id":"s8","name":"二房东房源是否出示有效的转租授权文件","weight":2},
    {"id":"s9","name":"水电收费标准明确，无模糊加价","weight":2},
    {"id":"s10","name":"物业费、网费等附加费用全部提前告知","weight":2},
    {"id":"s11","name":"违约金计算上限在合同写明","weight":2},
    {"id":"s12","name":"是否出现低价引流，实际无该价位房源现象","weight":2},
    {"id":"s13","name":"看房不预先收取看房费、信息费","weight":2},
    {"id":"s14","name":"房屋产权可核验（房产证/备案）","weight":2},
    {"id":"s15","name":"不存在强迫快速签约话术施压","weight":2},
]

def calc_channel_score(item_dict):
    total_weight = sum(x["weight"] for x in SCORE_ITEMS)
    obtain = 0
    for k, val in item_dict.items():
        obtain += val
    score = (obtain / total_weight)*100
    return round(score,1), obtain

# ===================== 主导航 =====================
menu = st.sidebar.radio(
    "📋 工具导航（四大模块+对比）",
    PAGES,
    key="menu_nav"
)

# ---------------- 首页 ----------------
if menu == P_HOME:
    st.title("大学生租房决策评估工具-这房到底值不值得租？")
    st.markdown("""
> 课题：**信息渠道、隐形交易成本对高校应届毕业生租房决策偏差的影响研究‑附轻量化决策评估工具**
> 本工具为研究原型，**不做房源展示，不参与交易撮合，无商业利益**

### ✨核心能力
1. ⭐**渠道可信度评分卡**：评估房源渠道信息失真风险，输出信任得分
2. 💰**首年隐性成本计算器**：核算货币类隐性支出；通勤时长单独展示作为生活参考
3. 🧠**决策偏差自查**：检测低价锚定、时间压力、长约风险
4. 📄**综合评估报告**：汇总结果
5. ⚖️**房源对比**：多套房源横向对比筛选
> 🛡隐私说明：全部计算本地完成，主动导出才会保存记录
""")
    next_step_button(P1, "👉 开始评估：进入 Part I 渠道可信度评分卡")

# ----------------模块一：渠道可信度评分卡----------------
elif menu == P1:
    st.header("⭐Part I｜渠道与房源可信度评分卡")
    # 新增：新开一套房源按钮
    if st.button("🆕 评估一套新房源（清空当前草稿，对比列表保留）"):
        start_new_house()
        st.success("已清空当前草稿，可以录入下一套房源！")
        st.rerun()

    st.subheader("第一步：给这套房源起个名称（后续对比会用到）")
    name_input = st.text_input("房源名称", value=st.session_state.house_name, placeholder="例：房源A｜财大东门")
    if st.button("✅确认房源名称"):
        st.session_state.house_name = name_input.strip()
        if not st.session_state.house_name:
            st.warning("房源名称不能为空！")
        else:
            st.success(f"已记录房源：{st.session_state.house_name}")

    if st.session_state.house_name:
        st.markdown("15项客观核验清单，每项0分(不满足) /1分部分满足 /2分完全满足，输出0‑100信任分数")
        user_score = {}
        with st.form("score_form"):
            for it in SCORE_ITEMS:
                opt_tuple = st.radio(
                    f"{it['name']}",
                    options=[("0 不满足",0),("1 部分满足",1),("2 完全满足",2)],
                    horizontal=True,
                    key=it["id"]
                )
                score_val = opt_tuple[1]
                user_score[it["id"]] = score_val
            submitted = st.form_submit_button("✅计算可信度得分")

        if submitted:
            st.session_state.score_card = user_score
            final_score, get_point = calc_channel_score(user_score)
            st.divider()
            st.subheader(f"房源渠道信任综合得分：**{final_score} /100**")
            if final_score >=70:
                st.success(f"✅风险较低，可以继续审慎谈判，得分依据：共拿到 {get_point}/30 分项分值")
            elif 40 <= final_score <70:
                st.warning(f"⚠中等风险，强烈建议逐项复核问题项，拿到 {get_point}/30")
            else:
                st.error(f"🔴高风险！强烈建议更换房源/渠道，拿到 {get_point}/30")
            st.caption("本评分仅作为决策参考，不构成法律担保。")

        next_step_button(
            P2,
            "👉 下一步：进入 Part II 首年隐性成本计算器",
            "提示：建议先提交计算得分保存结果。"
        )
    else:
        st.info("请先填写并确认房源名称，再开始评分！")

# ----------------模块二：首年隐性成本计算器----------------
elif menu == P2:
    st.header("💰Part II｜首年隐性成本计算器")
    st.markdown("""
> 说明：
> ✅【计入金钱成本】租金、押金占用价值、中介费、水电加价、通勤交通费、搬家费、违约风险期望损失
> ⏱【仅参考，不计入金钱】通勤时长，用来判断生活便利度
""")
    with st.form("cost_calc_form"):
        col1,col2 = st.columns(2)
        with col1:
            nominal_rent = st.number_input("名义月租金（元）",min_value=0,value=2200,step=100)
            deposit_month = st.number_input("押金相当于几个月租金",min_value=0.0,value=1.0,step=0.5)
            agency_fee = st.number_input("中介费总金额（元，0代表无中介费）",min_value=0,value=1100)
            extra_util_month = st.number_input("每月水电物业加价（超出正常水平部分，元）",min_value=0,value=0)
            commute_oneway_min = st.number_input("单程通勤时间（分钟）", min_value=0, value=30, step=5)
            commute_oneway_fee = st.number_input("单程通勤交通费（元）", min_value=0, value=3, step=1)
            commute_days = st.number_input("每月通勤天数", min_value=1, value=22, step=1)
        with col2:
            move_furniture_cost = st.number_input("搬家+家具一次性支出（元）",min_value=0,value=600)
            risk_level = st.selectbox("提前退租风险档位","低｜中｜高".split("｜"))
            penalty_mult = st.number_input("提前解约违约金（几个月租金）",min_value=0.0,value=1.0)
        submit_cost = st.form_submit_button("🧮计算首年真实租房总成本")

    if submit_cost:
        # 通勤相关
        round_min = commute_oneway_min * 2
        month_commute_hour = round_min * commute_days / 60
        month_commute_fee = commute_oneway_fee * 2 * commute_days

        deposit_total = deposit_month * nominal_rent
        deposit_occupy_cost = deposit_total * 0.002
        util_year = extra_util_month *12
        commute_fee_year = month_commute_fee * 12
        nominal_year_rent = nominal_rent *12
        risk_map = {"低":0.1,"中":0.35,"高":0.6}
        prob = risk_map[risk_level]
        penalty_expect = penalty_mult * nominal_rent * prob

        total_real_cost = (nominal_year_rent
                           + deposit_occupy_cost
                           + agency_fee
                           + util_year
                           + commute_fee_year
                           + move_furniture_cost
                           + penalty_expect)
        multiple = round(total_real_cost / nominal_year_rent,2)
        avg_month_real = round(total_real_cost /12,2)

        cost_out = {
            "名义月租金":nominal_rent,
            "名义全年租金":nominal_year_rent,
            "押金金额":deposit_total,
            "押金占用机会成本":round(deposit_occupy_cost,2),
            "中介费":agency_fee,
            "年水电物业加价":util_year,
            "年通勤交通费":commute_fee_year,
            "搬家家具一次性支出":move_furniture_cost,
            "退租风险期望损失":round(penalty_expect,2),
            "首年真实总支出":round(total_real_cost,2),
            "真实支出/名义租金倍数":multiple,
            "月均摊真实成本":avg_month_real,
            "每月通勤总小时": round(month_commute_hour,2),
            "每月通勤交通费":month_commute_fee
        }
        st.session_state.cost_input = cost_out

        st.divider()
        st.subheader("📊计算结果")
        st.dataframe(pd.DataFrame.from_dict(cost_out,orient="index",columns=["金额/数值"]))
        st.info(f"""
**核心结论**
- 挂牌名义全年租金：{nominal_year_rent:.2f}元
- ✨**首年全部真实货币总支出：{total_real_cost:.2f}元**
- 📈真实支出是名义租金的 {multiple} 倍
- 📅每月实际摊下来成本约：{avg_month_real:.2f}元
- ⏱每月通勤合计：{month_commute_hour:.2f} 小时
> 提示：倍数>1.3说明隐形交易成本占比较高，签约前务必逐项核对收费！
""")

    next_step_button(
        P3,
        "👉 下一步：进入 Part III 决策偏差自查",
        "提示：建议先点「🧮计算首年真实租房总成本」保存本页结果。"
    )

# ----------------模块三：决策偏差自查模块----------------
elif menu == P3:
    st.header("🧠Part III｜决策偏差自查（签约前的思考）")
    st.markdown("""
> 行为经济学启发式偏差自检：锚定效应(低价引流)｜时间压力偏差｜现状偏差（盲目签长约）
> ⚠这不是心理测试，是签约前提醒工具；输出为建议，不替你做决策。
""")
    bias_qs = [
        {"qid":"b1",
         "question":"看到平台低价房源后，你的心理预期价格被明显拉低，现实很难找到该价位房子？",
         "opt":["完全没有","轻微有一点","明显被低价锚定，预期被拉低"]},
        {"qid":"b2",
         "question":"现在留给你看房做决定时间很短，被迫需要几天内快速签约？",
         "opt":["时间充裕，可以慢慢比价","有点赶但还能核验全部条款","非常紧迫，需要仓促定下来"]},
        {"qid":"b3",
         "question":"是否打算签远超过自己计划居住周期的长约，为了“以防后患”？",
         "opt":["租期与计划居住时长匹配","稍微长一点，可接受","明显长于自己计划，担心后续违约"]},
    ]
    redline_checklist = [
        "✅押金退还全部条件必须写进书面合同，拒绝仅口头承诺",
        "✅违约金上限、计算方式书面写明，拒绝模糊表述",
        "✅所有中介、物业、水电收费全部落在书面上，拒绝口头收费",
        "✅二房东务必留存转租授权文件复印件",
        "✅警惕话术催促“今天不签房子就没了”，可以暂缓签约"
    ]
    answers = {}
    with st.form("bias_form"):
        for q in bias_qs:
            ans = st.radio(q["question"],options=q["opt"],horizontal=True,key=q["qid"])
            answers[q["qid"]]=ans
        st.markdown("### 🚨签约前红线清单（全部核对一遍！）")
        for item in redline_checklist:
            st.checkbox(item,key=item)
        submit_bias = st.form_submit_button("🔍获取偏差自查反馈")

    if submit_bias:
        st.session_state.bias_answer = answers
        st.divider()
        st.subheader("📋自检反馈")
        a1 = answers["b1"]
        if a1 == "明显被低价锚定，预期被拉低":
            st.error("🔴【锚定效应风险】你很可能被虚假低价房源锚定预期！不要拿平台低价挂牌作为你的预算基准，请回到成本计算器重新建立现实预算。")
        elif a1 == "轻微有一点":
            st.warning("⚠【低价锚定】注意甄别挂牌低价，优先看同小区真实成交，不要被标价误导")
        else:
            st.success("✅锚定风险低，你的价格预期比较理性")

        a2 = answers["b2"]
        if a2 == "非常紧迫，需要仓促定下来":
            st.error("🔴【时间压力风险】时间压力会大幅放大租房决策偏差！尽量争取更多看房比对时间，不要迫于话术仓促签约。")
        elif a2 == "有点赶但还能核验全部条款":
            st.warning("⚠【时间压力】虽然有点赶，但务必坚持完成全部核验清单再签字")
        else:
            st.success("✅时间压力风险低")

        a3 = answers["b3"]
        if a3 == "明显长于自己计划，担心后续违约":
            st.error("🔴【现状偏差风险】盲目签超长合约，未来提前退租会产生高额违约风险！回到计算器看违约风险敞口。")
        elif a3 == "稍微长一点，可接受":
            st.warning("⚠【长约风险】确认提前退租的违约金条款，评估自身变动风险")
        else:
            st.success("✅租期规划合理")

    next_step_button(
        P4,
        "👉 下一步：生成 Part IV 房源综合评估报告",
        "提示：建议先点「🔍获取偏差自查反馈」保存本页作答。"
    )

# ---------------- Part IV 自动综合报告 ----------------
elif menu == P4:
    st.header("📄 Part IV｜房源综合评估报告（自动汇总）")
    score_dict = st.session_state.score_card
    cost_data = st.session_state.cost_input
    bias_ans = st.session_state.bias_answer
    house_name = st.session_state.house_name

    if not score_dict or not cost_data or not bias_ans or not house_name:
        st.warning("⚠ 请先依次完成：Part I渠道可信度评分、Part II隐性成本测算、Part III决策偏差自查，并填写房源昵称！")
    else:
        trust_score, _ = calc_channel_score(score_dict)
        total_cost = cost_data.get("首年真实总支出", 0)
        multiple = cost_data.get("真实支出/名义租金倍数", 0)
        monthly_avg = cost_data.get("月均摊真实成本", 0)
        commute_h = cost_data.get("每月通勤总小时", 0)
        commute_fee_m = cost_data.get("每月通勤交通费",0)

        if trust_score >= 70:
            trust_conclusion = "✅ 渠道风险较低，资质信息相对完善，可以继续沟通核验细节。"
        elif trust_score >= 40:
            trust_conclusion = "⚠ 渠道存在中等风险，务必逐条核对合同、资质、收费说明。"
        else:
            trust_conclusion = "🔴 渠道风险偏高，不建议承租，优先更换房源或中介。"

        if multiple > 1.3:
            cost_conclusion = "⚠ 隐性成本占比较高，实际租房负担明显高于挂牌租金。"
        else:
            cost_conclusion = "✅ 隐性成本可控，挂牌租金和实际支出差距不大。"

        risk_list = []
        a1 = bias_ans.get("b1", "")
        if a1 == "明显被低价锚定，预期被拉低":
            risk_list.append("🔴 低价锚定风险：容易被低价吸引而忽略隐患")
        elif a1 == "轻微有一点":
            risk_list.append("⚠ 轻微低价锚定倾向，理性对比房源")

        a2 = bias_ans.get("b2", "")
        if a2 == "非常紧迫，需要仓促定下来":
            risk_list.append("🔴 时间压力风险：仓促签约容易踩坑")
        elif a2 == "有点赶但还能核验全部条款":
            risk_list.append("⚠ 时间紧张，放慢节奏，逐项核验合同")

        a3 = bias_ans.get("b3", "")
        if a3 == "明显长于自己计划，担心后续违约":
            risk_list.append("🔴 租期不匹配风险：提前退租违约金风险大")
        elif a3 == "稍微长一点，可接受":
            risk_list.append("⚠ 留意提前解约条款，确认违约金规则")

        if not risk_list:
            risk_list.append("✅ 暂未发现明显决策偏差风险，保持理性判断即可")

        st.subheader(f"房源：{house_name}")
        st.subheader("一、渠道可信度评估")
        st.metric("渠道信任得分", f"{trust_score} / 100")
        st.write(trust_conclusion)

        st.subheader("二、租房成本与通勤情况")
        st.write(f"- 首年全部真实货币支出：{total_cost} 元")
        st.write(f"- 实际支出为挂牌租金的 {multiple} 倍")
        st.write(f"- 折算每月综合成本：{monthly_avg} 元")
        st.write(f"- 每月通勤时长：{commute_h} 小时｜每月通勤交通费：{commute_fee_m} 元")
        st.write(cost_conclusion)

        st.subheader("三、决策偏差风险筛查")
        for r in risk_list:
            st.write(r)

        st.divider()
        st.subheader("📌 综合总评")
        safe_flag = (trust_score >= 70) and (multiple <= 1.3) and all("✅" in x for x in risk_list)
        # 高风险触发条件：渠道信任分<40，或任一🔴级偏差风险，
        # 或隐性成本倍数>1.3且同时出现⚠/🔴级偏差风险（不再只看信任分）
        high_flag = (
            (trust_score < 40)
            or any("🔴" in x for x in risk_list)
            or (multiple > 1.3 and any("⚠" in x for x in risk_list))
        )
        medium_flag = (not safe_flag) and (not high_flag)
        if safe_flag:
            final_conclusion = "这套房源整体条件稳妥，确认合同细节后可以考虑承租。"
            st.success("综合判断：" + final_conclusion)
        elif high_flag:
            final_conclusion = "风险偏高，谨慎承租，优先考虑其他房源。"
            st.error("综合判断：" + final_conclusion)
        elif medium_flag:
            final_conclusion = "存在部分风险点，核实清楚风险项之后再决定是否签约。"
            st.warning("综合判断：" + final_conclusion)
        st.caption("提示：本报告仅为风险参考，不构成签约建议。")

        # 组装对比条目
        compare_item = {
            "房源名称": house_name,
            "渠道信任得分": trust_score,
            "名义月租金": cost_data["名义月租金"],
            "首年真实总支出": total_cost,
            "月均摊成本": monthly_avg,
            "每月通勤小时": commute_h,
            "每月通勤交通费": commute_fee_m,
            "隐性成本倍数": multiple,
            "风险条数": len(risk_list),
            "综合结论": final_conclusion
        }
        # 回调追加
        st.button(
            "📥 将【"+house_name+"】加入房源对比清单",
            on_click=add_house_to_compare,
            args=(compare_item,)
        )
        st.info(f"当前对比清单一共有 {len(st.session_state.compare_list)} 套房源")

    next_step_button(
        P_COMPARE,
        "👉 下一步：进入房源对比页面",
        "提示：先确认是否把这套房源加入对比清单。"
    )

# ---------------- 房源对比页面 ----------------
elif menu == P_COMPARE:
    st.header("⚖️房源对比")
    if len(st.session_state.compare_list) == 0:
        st.info("对比清单是空的！先完成一套房源全部评估，在 Part IV 加入对比。")
    else:
        df_compare = pd.DataFrame(st.session_state.compare_list)
        st.dataframe(df_compare, use_container_width=True)
        st.subheader("💡筛选参考思路")
        st.markdown("优先兼顾：渠道得分高、首年总支出低、通勤负担小、风险提示少")
        if st.button("🗑️清空全部对比列表"):
            st.session_state.compare_list = []
            st.rerun()
    next_step_button(P5, "👉 下一步：导出本次评估记录")

# ----------------导出脱敏评估记录----------------
elif menu == P5:
    st.header("📤导出本次会话评估记录（无个人身份信息）")
    st.markdown("""
    下载的 JSON 为底层存档，包含当前房源评估数据 + 房源对比清单。
    想要直观可读结论，请切换到【📄 Part IV｜自动生成房源综合评估报告】。
    """)
    out_data = {
        "当前评估房源名称": st.session_state.house_name,
        "模块一渠道评分卡填写":st.session_state.score_card,
        "模块二隐性成本计算结果":st.session_state.cost_input,
        "模块三决策偏差作答":st.session_state.bias_answer,
        "房源对比列表": st.session_state.compare_list
    }
    json_str = json.dumps(out_data,ensure_ascii=False,indent=2)
    buffer = StringIO(json_str)
    st.download_button(
        label="📥下载本次评估为JSON文件(本地保存)",
        data=buffer,
        file_name="租房评估记录_脱敏.json",
        mime="application/json"
    )

# ----------------关于研究----------------
elif menu == P6:
    st.header("ℹ关于本原型工具")
    st.markdown("""
**课题题目**：信息渠道、隐形交易成本对高校应届毕业生租房决策偏差的影响研究‑附轻量化决策评估工具
> 西南财经大学 数据分析与可视化个人项目

### 📖工具对应开题报告设计
1. 模块一：渠道可信度评分卡｜15项核验清单
2. 模块二：首年隐性成本计算器｜区分货币成本 + 通勤时长参考
3. 模块三：决策偏差自查模块｜锚定、时间压力、现状偏差
4. 模块四：自动综合评估报告｜汇总三项结果
5. 新增：房源对比页面，支持多套横向筛选

### 🔒设计约束
- ❌不抓取任何外部房源数据，规避爬虫合规风险
- ❌不做房源撮合，无商业合作，保持中立
- ✅全部计算规则透明可复核
""")


