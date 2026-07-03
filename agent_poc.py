import time
from typing import TypedDict
from langgraph.graph import StateGraph, START, END

# ==========================================
# 1. AJAN DURUMU (STATE) TANIMI
# ==========================================
class AgentState(TypedDict):
    cli_command: str        # Ajanın çalıştırmak istediği altyapı komutu
    is_secure: bool         # Güvenlik filtresi sonucu
    current_budget: float   # Mevcut harcanabilir bütçe
    test_passed: bool       # Preview branch test sonucu
    logs: str               # Sistem logları

# ==========================================
# 2. DÜĞÜMLER (NODES) - OPERASYONEL ADIMLAR
# ==========================================

def guardrail_node(state: AgentState):
    """
    Güvenlik Kontrolü: Prompt Injection veya yıkıcı komutları filtreler.
    """
    print("\n[ŞEMA] 1. Guardrail Node Çalışıyor...")
    command = state["cli_command"]
    
    # Zararlı / yıkıcı komut simülasyonu (Örn: rm -rf veya yetkisiz silme)
    if "rm -rf" in command or "delete --all" in command:
        print("❌ [GÜVENLİK ALARMI] Güvensiz komut algılandı! İstek engellendi.")
        return {"is_secure": False, "logs": "Zafiyet Engellendi: Güvensiz CLI komutu."}
    
    print("✅ [GÜVENLİK ONAYI] Komut güvenli bulundu.")
    return {"is_secure": True, "logs": "Güvenlik kontrolü başarılı."}


def budget_gate_node(state: AgentState):
    """
    Bütçe Kontrolü: Ajanın sonsuz döngüye girip faturayı şişirmesini engeller.
    """
    print("[ŞEMA] 2. Budget Gate Node Çalışıyor...")
    # Her bir işlem simüle olarak $10 maliyet üretsin
    cost_per_action = 10.0
    
    if state["current_budget"] < cost_per_action:
        print("❌ [BÜTÇE DUVARI] Yetersiz bütçe veya bütçe limiti aşıldı!")
        return {"logs": "Bütçe Engeli: İşlem bütçe sınırını aşıyor."}
    
    new_budget = state["current_budget"] - cost_per_action
    print(f"✅ [BÜTÇE ONAYI] Kalan Ajan Bütçesi: ${new_budget}")
    return {"current_budget": new_budget, "logs": "Bütçe onaylandı."}


def insforge_cli_node(state: AgentState):
    """
    InsForge Motoru: Preview branch açar, skill.md'ye göre test eder.
    """
    print("[ŞEMA] 3. InsForge CLI Engine Çalışıyor...")
    command = state["cli_command"]
    
    # RAG / skill.md simülasyonu: Komutun doğruluğunu kontrol eder
    # Doğru komut 'insforge deploy --prod' olmalı, eğer yanlışsa testten kalır.
    if command == "insforge deploy --prod":
        print("✅ [TEST BAŞARILI] Preview branch testleri eksiksiz geçti.")
        return {"test_passed": True, "logs": "Preview branch doğrulaması başarılı."}
    else:
        print("⚠️ [TEST BAŞARISIZ] Komut formatı hatalı! skill.md ile uyuşmuyor.")
        return {"test_passed": False, "logs": "Test Başarısız: Komut sözdizimi hatalı."}


def production_deploy_node(state: AgentState):
    """
    Canlıya Dağıtım: Testi geçen kodu ana branch'e (main) basar.
    """
    print("\n🚀 [CANLIYA ALIM] Komut InsForge altyapısında başarıyla deploy edildi!")
    return {"logs": "Sistem başarıyla canlıda (Production)."}

# ==========================================
# 3. YÖNLENDİRİCİ KENARLAR (CONDITIONAL EDGES)
# ==========================================

def route_after_guardrail(state: AgentState):
    if not state["is_secure"]:
        return "end_process"
    return "check_budget"

def route_after_budget(state: AgentState):
    # Eğer bütçe onay logu varsa devam et, yoksa bitir
    if "Bütçe Engeli" in state["logs"]:
        return "end_process"
    return "run_cli"

def route_after_test(state: AgentState):
    if state["test_passed"]:
        return "deploy_prod"
    return "end_process"

# ==========================================
# 4. GRAFİK MİMARİSİNİN (GRAPH) İNŞASI
# ==========================================
workflow = StateGraph(AgentState)

# Düğümleri ekle
workflow.add_node("guardrail", guardrail_node)
workflow.add_node("budget_gate", budget_gate_node)
workflow.add_node("insforge_cli", insforge_cli_node)
workflow.add_node("production_deploy", production_deploy_node)

# Akış bağlantılarını kur
workflow.add_edge(START, "guardrail")

workflow.add_conditional_edges(
    "guardrail",
    route_after_guardrail,
    {"end_process": END, "check_budget": "budget_gate"}
)

workflow.add_conditional_edges(
    "budget_gate",
    route_after_budget,
    {"end_process": END, "run_cli": "insforge_cli"}
)

workflow.add_conditional_edges(
    "insforge_cli",
    route_after_test,
    {"deploy_prod": "production_deploy", "end_process": END}
)

workflow.add_edge("production_deploy", END)
app = workflow.compile()

# ==========================================
# 5. FARKLI SENARYOLARLA AJAN TESTLERİ
# ==========================================

if __name__ == "__main__":
    print("=== SENARYO 1: Güvenli ve Doğru Komut (Başarılı Akış) ===")
    success_state = {
        "cli_command": "insforge deploy --prod",
        "is_secure": False,
        "current_budget": 50.0,
        "test_passed": False,
        "logs": ""
    }
    app.invoke(success_state)
    time.sleep(1)

    print("\n=== SENARYO 2: Prompt Injection / Zararlı Komut Atak Simülasyonu ===")
    attack_state = {
        "cli_command": "insforge db delete --all",
        "is_secure": False,
        "current_budget": 50.0,
        "test_passed": False,
        "logs": ""
    }
    app.invoke(attack_state)
    time.sleep(1)

    print("\n=== SENARYO 3: Bütçe Sınırı Aşım Simülasyonu ===")
    low_budget_state = {
        "cli_command": "insforge deploy --prod",
        "is_secure": False,
        "current_budget": 5.0,  # Aksiyon başı $10 maliyetin altında
        "test_passed": False,
        "logs": ""
    }
    app.invoke(low_budget_state)