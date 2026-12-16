import ast
import json
import operator
import os

from kivy.animation import Animation
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.scrollview import ScrollView
from kivy.utils import platform
from kivymd.app import MDApp
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.button import MDIconButton, MDRaisedButton
from kivymd.uix.gridlayout import MDGridLayout
from kivymd.uix.label import MDLabel
from kivymd.uix.list import MDList, OneLineListItem

# Tamaño de ventana solo al probar en la computadora
if platform not in ("android", "ios"):
    Window.size = (400, 760)

MAX_HISTORIAL = 200
ALTO_HISTORIAL = dp(220)

# ---------------------------------------------------------------------------
# Paleta pastel
# ---------------------------------------------------------------------------
FONDO = (0.70, 0.87, 0.86, 1)         # verde agua pastel (fondo)
AZUL_CLARO = (0.89, 0.95, 0.99, 1)    # números
MENTA = (0.87, 0.95, 0.94, 1)         # operadores
CREMA = (1.00, 0.95, 0.88, 1)         # C
ROSA = (1.00, 0.93, 0.95, 1)          # =, borrar historial
LILA = (0.90, 0.83, 0.95, 1)          # botón Historial
LILA_CLARO = (0.945, 0.894, 0.961, 1) # pantalla y panel del historial
TEXTO = (0.37, 0.29, 0.42, 1)         # morado grisáceo

# ---------------------------------------------------------------------------
# Evaluador seguro (sin usar eval)
# ---------------------------------------------------------------------------
OPERADORES = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def evaluar(expresion: str):
    def _ev(nodo):
        if isinstance(nodo, ast.Expression):
            return _ev(nodo.body)
        if isinstance(nodo, ast.Constant) and isinstance(nodo.value, (int, float)):
            return nodo.value
        if isinstance(nodo, ast.BinOp) and type(nodo.op) in OPERADORES:
            return OPERADORES[type(nodo.op)](_ev(nodo.left), _ev(nodo.right))
        if isinstance(nodo, ast.UnaryOp) and type(nodo.op) in OPERADORES:
            return OPERADORES[type(nodo.op)](_ev(nodo.operand))
        raise ValueError("Expresión no válida")

    return _ev(ast.parse(expresion, mode="eval"))


def formatear(numero) -> str:
    if isinstance(numero, float):
        if numero.is_integer():
            return str(int(numero))
        return f"{numero:.10f}".rstrip("0").rstrip(".")
    return str(numero)


# ---------------------------------------------------------------------------
# Pantalla principal
# ---------------------------------------------------------------------------
class Calculadora(MDBoxLayout):

    def __init__(self, **kwargs):
        super().__init__(
            orientation="vertical",
            md_bg_color=FONDO,
            padding=dp(10),
            spacing=dp(8),
            **kwargs,
        )
        self.expresion = ""
        self.acaba_de_calcular = False
        self.historial_abierto = False

        # Título
        self.add_widget(
            MDLabel(
                text="MI CALCULADORA",
                halign="center",
                font_style="H4",
                bold=True,
                theme_text_color="Custom",
                text_color=TEXTO,
                size_hint_y=None,
                height=dp(60),
            )
        )

        # Pantalla
        pantalla = MDBoxLayout(
            orientation="vertical",
            md_bg_color=LILA_CLARO,
            radius=[dp(14)],
            padding=(dp(14), dp(6)),
            size_hint_y=None,
            height=dp(100),
        )
        self.lbl_anterior = MDLabel(
            text="", halign="right", font_style="Subtitle1",
            theme_text_color="Custom", text_color=(0.55, 0.47, 0.60, 1),
        )
        self.lbl_pantalla = MDLabel(
            text="0", halign="right", font_style="H4",
            theme_text_color="Custom", text_color=TEXTO,
        )
        pantalla.add_widget(self.lbl_anterior)
        pantalla.add_widget(self.lbl_pantalla)
        self.add_widget(pantalla)

        # Teclado numérico
        teclas = [
            ["7", "8", "9", "/"],
            ["4", "5", "6", "*"],
            ["1", "2", "3", "-"],
            ["C", "0", ".", "+"],
        ]
        grid = MDGridLayout(cols=4, spacing=dp(8))
        for fila in teclas:
            for t in fila:
                if t in ("/", "*", "-", "+"):
                    color = MENTA
                elif t == "C":
                    color = CREMA
                else:
                    color = AZUL_CLARO
                grid.add_widget(self.crear_boton(t, color, "26sp"))
        self.add_widget(grid)

        # Botón "="
        self.add_widget(
            self.crear_boton("=", ROSA, "34sp", alto=dp(64))
        )

        # Fila inferior: Historial + borrar
        fila_hist = MDBoxLayout(
            spacing=dp(8), size_hint_y=None, height=dp(54)
        )
        btn_hist = MDRaisedButton(
            text="Historial",
            size_hint=(1, 1),
            md_bg_color=LILA,
            text_color=TEXTO,
            font_size="18sp",
            on_release=lambda b: self.toggle_historial(),
        )
        btn_borrar = MDIconButton(
            icon="delete-outline",
            md_bg_color=ROSA,
            theme_icon_color="Custom",
            icon_color=TEXTO,
            on_release=lambda b: self.borrar_historial(),
        )
        fila_hist.add_widget(btn_hist)
        fila_hist.add_widget(btn_borrar)
        self.add_widget(fila_hist)

        # Panel del historial (empieza cerrado)
        self.panel = MDBoxLayout(
            md_bg_color=LILA_CLARO,
            radius=[dp(14)],
            size_hint_y=None,
            height=0,
            opacity=0,
            disabled=True,
        )
        scroll = ScrollView()
        self.lista = MDList()
        scroll.add_widget(self.lista)
        self.panel.add_widget(scroll)
        self.add_widget(self.panel)

    def crear_boton(self, texto, color, tam_fuente, alto=None):
        btn = MDRaisedButton(
            text=texto,
            md_bg_color=color,
            text_color=TEXTO,
            font_size=tam_fuente,
            on_release=lambda b: self.presionar(b.text),
        )
        if alto:
            btn.size_hint = (1, None)
            btn.height = alto
        else:
            btn.size_hint = (1, 1)
        return btn

    # --- lógica de la calculadora ------------------------------------------
    def actualizar(self):
        self.lbl_pantalla.text = self.expresion or "0"

    def presionar(self, tecla):
        operadores = ("+", "-", "*", "/")

        if tecla == "C":
            self.expresion = ""
            self.lbl_anterior.text = ""
        elif tecla == "=":
            self.calcular()
            return
        else:
            # Si venimos de un resultado y escribe un número, empieza de cero
            if self.acaba_de_calcular and tecla not in operadores:
                self.expresion = ""
            # Evitar dos operadores seguidos (reemplaza el anterior)
            if (tecla in operadores and self.expresion
                    and self.expresion[-1] in operadores):
                self.expresion = self.expresion[:-1]
            # Evitar operador al inicio (salvo el menos)
            if tecla in operadores and not self.expresion and tecla != "-":
                return
            self.expresion += tecla

        self.acaba_de_calcular = False
        self.actualizar()

    def calcular(self):
        if not self.expresion:
            return
        try:
            resultado = formatear(evaluar(self.expresion))
        except ZeroDivisionError:
            self.lbl_pantalla.text = "No se divide entre 0"
            self.expresion = ""
            return
        except (ValueError, SyntaxError):
            self.lbl_pantalla.text = "Error"
            self.expresion = ""
            return

        MDApp.get_running_app().agregar_historial(self.expresion, resultado)

        self.lbl_anterior.text = f"{self.expresion} ="
        self.expresion = resultado
        self.acaba_de_calcular = True
        self.actualizar()

        if self.historial_abierto:
            self.cargar_lista()

    # --- historial ---------------------------------------------------------
    def toggle_historial(self):
        self.historial_abierto = not self.historial_abierto
        Animation.cancel_all(self.panel)

        if self.historial_abierto:
            self.cargar_lista()
            self.panel.disabled = False
            Animation(
                height=ALTO_HISTORIAL, opacity=1, d=0.3, t="out_quad"
            ).start(self.panel)
        else:
            anim = Animation(height=0, opacity=0, d=0.25, t="in_quad")
            anim.bind(
                on_complete=lambda *a: setattr(self.panel, "disabled", True)
            )
            anim.start(self.panel)

    def cargar_lista(self):
        self.lista.clear_widgets()
        historial = MDApp.get_running_app().historial

        if not historial:
            self.lista.add_widget(
                OneLineListItem(
                    text="Sin operaciones",
                    theme_text_color="Custom",
                    text_color=TEXTO,
                )
            )
            return

        # Más recientes primero
        for item in reversed(historial):
            self.lista.add_widget(
                OneLineListItem(
                    text=f"{item['expresion']} = {item['resultado']}",
                    theme_text_color="Custom",
                    text_color=TEXTO,
                    on_release=lambda w, r=item["resultado"]: self.usar_resultado(r),
                )
            )

    def usar_resultado(self, valor):
        self.expresion = valor
        self.acaba_de_calcular = True
        self.lbl_anterior.text = ""
        self.actualizar()

    def borrar_historial(self):
        MDApp.get_running_app().borrar_historial()
        self.cargar_lista()


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
class Miapp(MDApp):

    def build(self):
        self.title = "Mi Calculadora"
        self.theme_cls.theme_style = "Light"

        self.archivo = os.path.join(self.user_data_dir, "historial.json")
        self.historial = self.cargar_historial()

        return Calculadora()

    # --- persistencia -------------------------------------------------------
    def cargar_historial(self):
        try:
            with open(self.archivo, "r", encoding="utf-8") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    def guardar_historial(self):
        os.makedirs(os.path.dirname(self.archivo), exist_ok=True)
        with open(self.archivo, "w", encoding="utf-8") as f:
            json.dump(self.historial, f, ensure_ascii=False, indent=2)

    def agregar_historial(self, expresion, resultado):
        self.historial.append({"expresion": expresion, "resultado": resultado})
        self.historial = self.historial[-MAX_HISTORIAL:]
        self.guardar_historial()

    def borrar_historial(self):
        self.historial = []
        self.guardar_historial()


if __name__ == "__main__":
    Miapp().run()
