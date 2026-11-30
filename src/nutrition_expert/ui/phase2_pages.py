from PySide6.QtCore import Qt, QDate, Signal
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QFrame, QLabel, QPushButton, QDateEdit, QComboBox, QDoubleSpinBox,
    QDialog, QDialogButtonBox, QFormLayout, QTabWidget,
    QScrollArea, QInputDialog, QProgressBar)
from src.nutrition_expert.services.meal_log_service import MealLogService
from src.nutrition_expert.services.food_catalog_service import FoodCatalogService
from src.nutrition_expert.services.daily_nutrition_summary_service import DailyNutritionSummaryService
from src.nutrition_expert.services.meal_plan_service import MealPlanService
from src.nutrition_expert.ui.theme import apply_theme
from src.nutrition_expert.ui.notifications import NotificationDialog

MEALS = ("breakfast", "lunch", "dinner", "snack")
LABELS = {"breakfast": "Breakfast", "lunch": "Lunch", "dinner": "Dinner", "snack": "Snacks"}


class AddFoodDialog(QDialog):
    def __init__(self, foods, meal_type, catalog=None, parent=None):
        super().__init__(parent)
        self.catalog = catalog
        self.setWindowTitle("Add food to " + LABELS[meal_type])
        self.setMinimumWidth(430)
        layout = QVBoxLayout(self)
        title = QLabel("Add food to " + LABELS[meal_type]); title.setObjectName("sectionTitle"); layout.addWidget(title)
        form = QFormLayout()
        self.food = QComboBox(); self.food.setEditable(True); self.food.setInsertPolicy(QComboBox.InsertPolicy.NoInsert); self.food.setCurrentIndex(-1)
        for f in foods: self.food.addItem(f"{f['name']} · {f.get('category') or 'Food'}", f['food_id'])
        self.quantity = QDoubleSpinBox(); self.quantity.setRange(1, 5000); self.quantity.setDecimals(1); self.quantity.setValue(100); self.quantity.setSuffix(" g")
        self.detail = QLabel("Select an existing food from the database."); self.detail.setWordWrap(True)
        self.food.currentIndexChanged.connect(self._update_detail)
        form.addRow("Search food", self.food); form.addRow("Quantity", self.quantity); layout.addLayout(form); layout.addWidget(self.detail)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel); buttons.accepted.connect(self._accept); buttons.rejected.connect(self.reject); layout.addWidget(buttons); apply_theme(self)
    def _update_detail(self):
        idx = self.food.currentIndex()
        if idx >= 0:
            text = self.food.itemText(idx)
            if self.catalog:
                details = self.catalog.get_food_details(self.food.currentData())
                nutrients = (details or {}).get("nutrients", {})
                values = [f"{name}: {value['amount']} {value['unit']}" for name, value in nutrients.items() if value.get("amount") is not None]
                text += "\n" + (" · ".join(values[:5]) if values else "Nutrient measurements unavailable")
            self.detail.setText(text)
    def _accept(self):
        idx = self.food.currentIndex()
        if idx < 0 or self.food.currentText() != self.food.itemText(idx): NotificationDialog.warning(self, "Choose a food", "Select an existing food from the database search results."); return
        self.accept()


class DailyMealLogPage(QWidget):
    """Record actual consumption in the existing authenticated meal log."""
    def __init__(self, database_manager, session_manager, parent=None):
        super().__init__(parent)
        if database_manager is None: raise ValueError("A DatabaseManager is required.")
        if session_manager is None: raise ValueError("A SessionManager is required.")
        self.database = database_manager; self.session = session_manager; self.user_id = session_manager.get_current_user_id()
        if self.user_id is None: raise RuntimeError("An authenticated user is required for the daily meal log.")
        self.logs = MealLogService(database_manager, session_manager); self.catalog = FoodCatalogService(database_manager); self.summary = DailyNutritionSummaryService(database_manager, session_manager)
        self.foods = self.catalog.get_foods(limit=200)["foods"]
        root = QVBoxLayout(self); root.setContentsMargins(4, 4, 4, 4); root.setSpacing(14)
        bar = QFrame(); bar.setObjectName("panel"); bar.setMaximumHeight(78); row = QHBoxLayout(bar); row.addWidget(QLabel("Log date"))
        self.date = QDateEdit(QDate.currentDate()); self.date.setCalendarPopup(True); self.date.setDisplayFormat("dddd, dd MMM yyyy"); self.date.dateChanged.connect(self.refresh_data); row.addWidget(self.date); row.addStretch()
        self.day_total = QLabel("Calories unavailable"); self.day_total.setObjectName("summaryValue"); row.addWidget(self.day_total); root.addWidget(bar)
        grid = QGridLayout(); grid.setSpacing(12); self.meal_cards = {}
        for i, meal in enumerate(MEALS):
            card = QFrame(); card.setObjectName("recommendationPanel"); lay = QVBoxLayout(card); head = QHBoxLayout(); title = QLabel(LABELS[meal]); title.setObjectName("sectionTitle")
            add = QPushButton("+ Add Food"); add.clicked.connect(lambda checked=False, m=meal: self.add_food(m)); head.addWidget(title); head.addStretch(); head.addWidget(add); lay.addLayout(head)
            items = QVBoxLayout(); lay.addLayout(items); total = QLabel("No " + LABELS[meal].lower() + " recorded yet."); total.setObjectName("mutedText"); total.setWordWrap(True); lay.addWidget(total); self.meal_cards[meal] = (items, total); grid.addWidget(card, i // 2, i % 2)
        root.addLayout(grid)
        self.summary_label = QLabel("Daily nutrient summary"); self.summary_label.setObjectName("sectionTitle"); root.addWidget(self.summary_label)
        apply_theme(self); self.refresh_data()
    def _day(self): return self.date.date().toString("yyyy-MM-dd")
    @staticmethod
    def _nutrients(nutrients):
        values=[]
        for name in ("Energy", "Protein", "Carbohydrates", "Total Fat"):
            n=nutrients.get(name, {}); value=n.get("total") if n.get("complete") else n.get("partial_total")
            if value is not None: values.append(f"{name}: {value:g} {n.get('unit','')}")
        return "   ·   ".join(values) if values else "Nutrient totals unavailable"
    def refresh_data(self, *_):
        logs = self.logs.get_user_meal_logs(self.user_id, self._day()); summary = self.summary.get_daily_summary(self.user_id, self._day())
        for meal, (layout, total) in self.meal_cards.items():
            while layout.count():
                item=layout.takeAt(0); w=item.widget()
                if w: w.hide(); w.deleteLater()
            entries=[x for x in logs if x.get("meal_type")==meal]; data=summary["meal_breakdown"][meal]
            total.setText((f"{len(entries)} food entr{'y' if len(entries)==1 else 'ies'} · " + self._nutrients(data["nutrients"])) if entries else "No " + LABELS[meal].lower() + " recorded yet.")
            for entry in entries:
                line=QHBoxLayout(); label=QLabel(f"{entry.get('food_name','Food')} · {entry.get('quantity_grams',0):g} g"); label.setWordWrap(True); line.addWidget(label,1)
                edit=QPushButton("Edit"); edit.clicked.connect(lambda checked=False,e=entry:self.edit_food(e)); remove=QPushButton("Remove"); remove.clicked.connect(lambda checked=False,e=entry:self.remove_food(e)); line.addWidget(edit); line.addWidget(remove); layout.addLayout(line)
        energy=summary["daily_totals"].get("Energy",{}); self.day_total.setText(f"{energy['total']:,.0f} kcal" if energy.get("total") is not None else "Calories unavailable")
        self.summary_label.setText(
            "Daily totals · " + (
                self._nutrients(summary["daily_totals"])
                if summary.get("data_quality", {}).get("logged_entry_count", 0)
                else "No food recorded for this date"
            )
        )
    def add_food(self, meal):
        dialog=AddFoodDialog(self.foods,meal,self.catalog,self)
        if dialog.exec()!=QDialog.Accepted:return
        try:self.logs.create_meal_log(self.user_id,dialog.food.currentData(),dialog.quantity.value(),meal,self._day()); self.refresh_data()
        except Exception as e:NotificationDialog.error(self,"Could not add food",str(e))
    def edit_food(self, entry):
        dialog=AddFoodDialog(self.foods,entry["meal_type"],self.catalog,self); dialog.setWindowTitle("Edit food quantity"); dialog.quantity.setValue(float(entry.get("quantity_grams",100))); dialog.food.setCurrentIndex(dialog.food.findData(entry["food_id"]))
        if dialog.exec()!=QDialog.Accepted:return
        try:self.logs.update_meal_log(self.user_id,entry["meal_id"],quantity_grams=dialog.quantity.value()); self.refresh_data()
        except Exception as e:NotificationDialog.error(self,"Could not update food",str(e))
    def remove_food(self, entry):
        if not NotificationDialog.confirm(self,"Remove food",f"Remove {entry.get('food_name','this food')} from this day's log?"):return
        try:self.logs.delete_meal_log(self.user_id,entry["meal_id"]); self.refresh_data()
        except Exception as e:NotificationDialog.error(self,"Could not remove food",str(e))


class MealTrackingPage(QWidget):
    """Monitor actual intake; meal editing lives in Daily Meal Log."""
    log_requested = Signal()
    MEAL_TYPES = MEALS
    def __init__(self, database_manager, session_manager, parent=None):
        super().__init__(parent)
        if database_manager is None: raise ValueError("A DatabaseManager is required.")
        if session_manager is None: raise ValueError("A SessionManager is required.")
        self.database_manager=database_manager; self.session_manager=session_manager; self.current_user_id=session_manager.get_current_user_id()
        if not self.current_user_id: raise RuntimeError("An authenticated user is required for meal tracking.")
        self.meal_service=MealLogService(database_manager,session_manager); self.summary_service=DailyNutritionSummaryService(database_manager,session_manager)
        root=QVBoxLayout(self); root.setContentsMargins(4,4,4,4); root.setSpacing(14)
        bar=QFrame(); bar.setObjectName("panel"); bar.setMaximumHeight(78); row=QHBoxLayout(bar); title=QLabel("Actual intake overview"); title.setObjectName("sectionTitle"); self.date_selector=QDateEdit(QDate.currentDate()); self.date_selector.setCalendarPopup(True); self.date_selector.setDisplayFormat("dd MMM yyyy"); self.date_selector.dateChanged.connect(self.refresh_data); self.refresh_button=QPushButton("Refresh"); self.refresh_button.clicked.connect(self.refresh_data); self.add_button=QPushButton("Open Daily Meal Log"); self.add_button.clicked.connect(self.log_requested.emit)
        row.addWidget(title); row.addStretch(); row.addWidget(QLabel("Date")); row.addWidget(self.date_selector); row.addWidget(self.refresh_button); row.addWidget(self.add_button); root.addWidget(bar)
        self.calorie_status=QLabel(); self.calorie_status.setObjectName("pageTitle"); self.calorie_details=QLabel(); self.calorie_details.setObjectName("mutedText"); self.calorie_details.setWordWrap(True); root.addWidget(self.calorie_status); root.addWidget(self.calorie_details)
        self.calorie_progress=QProgressBar(); self.calorie_progress.setRange(0,100); self.calorie_progress.setTextVisible(False); root.addWidget(self.calorie_progress)
        macro_panel=QFrame(); macro_panel.setObjectName("panel"); macro_layout=QGridLayout(macro_panel); self.daily_nutrient_labels={}
        for index,(key,label) in enumerate((("Energy","Calories"),("Protein","Protein"),("Carbohydrates","Carbohydrates"),("Total Fat","Fat"))):
            cell=QVBoxLayout(); name=QLabel(label); name.setObjectName("mutedText"); value=QLabel("No intake recorded"); value.setObjectName("sectionTitle"); cell.addWidget(name); cell.addWidget(value); macro_layout.addLayout(cell,0,index); self.daily_nutrient_labels[key]=value
        root.addWidget(macro_panel)
        grid=QGridLayout(); self.meal_cards={}
        for i,m in enumerate(MEALS):
            card=QFrame(); card.setObjectName("recommendationPanel"); lay=QVBoxLayout(card); h=QLabel(LABELS[m]); h.setObjectName("sectionTitle"); body=QLabel("No intake recorded"); body.setWordWrap(True); body.setObjectName("mutedText"); lay.addWidget(h); lay.addWidget(body); self.meal_cards[m]=body; grid.addWidget(card,i//2,i%2)
        root.addLayout(grid); self.quality_warning=QLabel(); self.quality_warning.setObjectName("warningText"); self.quality_warning.setWordWrap(True); root.addWidget(self.quality_warning); apply_theme(self); self.refresh_data()
    def _get_selected_date(self): return self.date_selector.date().toString("yyyy-MM-dd")
    def refresh_data(self,*_):
        try:
            summary=self.summary_service.get_daily_summary(self.current_user_id,self._get_selected_date()); p=summary["daily_calorie_progress"]; consumed=p.get("consumed"); target=p.get("daily_target"); difference=p.get("remaining_or_over"); percentage=p.get("percentage_consumed")
            if consumed is not None and target is not None:
                self.calorie_status.setText(f"{consumed:,.0f} of {target:,.0f} kcal")
                self.calorie_details.setText(f"{'Remaining' if difference >= 0 else 'Over target'}: {abs(difference):,.0f} kcal · {percentage:,.0f}% of estimated target")
                self.calorie_progress.setValue(min(100, max(0, int(percentage))))
            else:
                self.calorie_status.setText(p.get("message") or "Calories unavailable")
                self.calorie_details.setText("Totals reflect actual logged foods only. Missing measurements are not counted as zero.")
                self.calorie_progress.setValue(0)
            logged_count=summary.get("data_quality",{}).get("logged_entry_count",0)
            for name, label in self.daily_nutrient_labels.items():
                nutrient=summary["daily_totals"].get(name,{})
                if not logged_count:
                    label.setText("No intake recorded")
                elif nutrient.get("complete") and nutrient.get("total") is not None:
                    label.setText(f"{nutrient['total']:g} {nutrient.get('unit','')}")
                elif nutrient.get("known_food_count",0):
                    label.setText(f"{nutrient.get('partial_total',0):g} {nutrient.get('unit','')} · partial")
                else:
                    label.setText("Measurement unavailable")
            for meal in MEALS:
                data=summary["meal_breakdown"][meal]; foods=[f"{x['food_name']} · {x['quantity_grams']:g} g" for x in data["foods"]]; self.meal_cards[meal].setText(("\n".join(foods) if foods else "No intake recorded")+("\n\n"+DailyMealLogPage._nutrients(data["nutrients"]) if data.get("food_count",0) else ""))
            quality=summary.get("data_quality",{}); self.quality_warning.setText("No food has been logged for this date yet." if not quality.get("logged_entry_count") else "Some nutrient totals are partial because logged foods lack measurements." if any(not n.get("complete") for n in summary["daily_totals"].values()) else "")
        except Exception as e:self.quality_warning.setText(f"Unable to load intake summary: {e}")


class MealPlannerPage(QWidget):
    """Generate and persist personal plans separately from meal_logs."""
    def __init__(self,database_manager,session_manager,parent=None):
        super().__init__(parent); self.session=session_manager; self.user_id=session_manager.get_current_user_id(); self.service=MealPlanService(database_manager,session_manager); self.active_granularity="daily"
        root=QVBoxLayout(self); root.setContentsMargins(4,4,4,4); root.setSpacing(12); controls=QFrame(); controls.setObjectName("panel"); controls.setMaximumHeight(78); row=QHBoxLayout(controls); self.date=QDateEdit(QDate.currentDate()); self.date.setCalendarPopup(True); self.date.setDisplayFormat("dd MMM yyyy"); row.addWidget(QLabel("Plan date")); row.addWidget(self.date)
        self.daily_btn=QPushButton("Generate Daily Plan"); self.daily_btn.clicked.connect(self.generate_daily); self.weekly_btn=QPushButton("Generate Weekly Plan"); self.weekly_btn.clicked.connect(self.generate_weekly); self.regen_btn=QPushButton("Regenerate Day"); self.regen_btn.clicked.connect(self.regenerate_day); row.addStretch(); row.addWidget(self.daily_btn); row.addWidget(self.weekly_btn); row.addWidget(self.regen_btn); root.addWidget(controls)
        self.date.dateChanged.connect(lambda *_: self.load_existing())
        self.tabs=QTabWidget(); self.daily_container=QWidget(); self.daily_layout=QVBoxLayout(self.daily_container); self.daily_layout.setAlignment(Qt.AlignTop); scroll=QScrollArea(); scroll.setWidgetResizable(True); scroll.setWidget(self.daily_container); self.tabs.addTab(scroll,"Daily")
        self.weekly_container=QWidget(); self.weekly_layout=QVBoxLayout(self.weekly_container); self.weekly_layout.setAlignment(Qt.AlignTop); scroll2=QScrollArea(); scroll2.setWidgetResizable(True); scroll2.setWidget(self.weekly_container); self.tabs.addTab(scroll2,"Weekly"); root.addWidget(self.tabs,1); self.status=QLabel(); self.status.setWordWrap(True); self.status.setObjectName("mutedText"); root.addWidget(self.status); apply_theme(self); self.load_existing()
    def _date(self):return self.date.date().toString("yyyy-MM-dd")
    @staticmethod
    def _clear(layout):
        while layout.count():
            item=layout.takeAt(0); w=item.widget()
            if w:w.hide(); w.deleteLater()
    def load_existing(self):
        self._show_daily(self.service.get_plan(self.user_id,self._date(),granularity=self.active_granularity))
        monday=self.date.date().addDays(-self.date.date().dayOfWeek()+1).toString("yyyy-MM-dd")
        self._show_week(self.service.get_week(self.user_id,monday,granularity="weekly"))
    def generate_daily(self):
        try:self.active_granularity="daily"; self._show_daily(self.service.generate_daily_plan(self.user_id,self._date())); self.status.setText("Generated from eligible foods with recorded nutrition values.")
        except Exception as e:self.status.setText(str(e))
    def regenerate_day(self):
        try:self._show_daily(self.service.regenerate_day(self.user_id,self._date(),self.active_granularity)); self.status.setText("The selected day was regenerated.")
        except Exception as e:self.status.setText(str(e))
    def generate_weekly(self):
        try:
            monday=self.date.date().addDays(-self.date.date().dayOfWeek()+1).toString("yyyy-MM-dd"); result=self.service.generate_weekly_plan(self.user_id,monday,replace=False); self.active_granularity="weekly"; self._show_week(result["days"]); self.tabs.setCurrentIndex(1); self.status.setText("Weekly plans generated and saved. Existing weekly plans were preserved.")
        except Exception as e:self.status.setText(str(e))
    def _show_daily(self,plan):
        self._clear(self.daily_layout)
        if not plan:self.daily_layout.addWidget(QLabel("No saved plan for this day. Generate a Daily Plan to create one.")); return
        target=plan.get("target_calories"); actual=plan["totals"].get("Energy"); title=QLabel(f"{plan['plan_date']} · Planned {actual:,.0f} kcal / target {target:,.0f} kcal" if actual is not None and target else plan["plan_date"]); title.setObjectName("sectionTitle"); self.daily_layout.addWidget(title)
        for meal in MEALS:
            card=QFrame(); card.setObjectName("recommendationPanel"); lay=QVBoxLayout(card); h=QLabel(LABELS[meal]); h.setObjectName("sectionTitle"); lay.addWidget(h)
            for item in plan["meals"][meal]:
                r=QHBoxLayout(); nutrient=DailyMealLogPage._nutrients({k:{"total":v["amount"],"partial_total":v["amount"],"complete":True,"unit":v["unit"]} for k,v in item["nutrients"].items()}); label=QLabel(f"{item['name']} · {item['quantity_grams']:g} g\n{nutrient}"); label.setWordWrap(True); r.addWidget(label,1); edit=QPushButton("Quantity"); edit.clicked.connect(lambda checked=False,x=item:self.edit_quantity(x)); repl=QPushButton("Replace meal"); repl.clicked.connect(lambda checked=False,m=meal:self.replace_meal(m)); r.addWidget(edit); r.addWidget(repl); lay.addLayout(r)
            self.daily_layout.addWidget(card)
        note=QLabel("Informational planning only. Macro totals show known database measurements and may be incomplete; this profile has no supported macro targets."); note.setWordWrap(True); note.setObjectName("mutedText"); self.daily_layout.addWidget(note)
    def _show_week(self,days):
        self._clear(self.weekly_layout)
        if not days or not any(days):self.weekly_layout.addWidget(QLabel("Generate a Weekly Plan to view Monday through Sunday.")); return
        for plan in days:
            if not plan:
                continue
            card=QFrame(); card.setObjectName("recommendationPanel"); lay=QVBoxLayout(card); kcal=plan["totals"].get("Energy"); lay.addWidget(QLabel(f"{plan['plan_date']} · {kcal:,.0f} kcal planned" if kcal is not None else plan["plan_date"]))
            for meal in MEALS:
                line=QHBoxLayout(); label=QLabel(f"{LABELS[meal]}: "+(", ".join(f"{x['name']} ({x['quantity_grams']:g} g)" for x in plan["meals"][meal]) or "—")); label.setWordWrap(True); line.addWidget(label,1)
                replace=QPushButton("Replace"); replace.clicked.connect(lambda checked=False,d=plan["plan_date"],m=meal:self.replace_weekly_meal(d,m)); line.addWidget(replace); lay.addLayout(line)
            regenerate=QPushButton("Regenerate day"); regenerate.clicked.connect(lambda checked=False,d=plan["plan_date"]:self.regenerate_weekly_day(d)); lay.addWidget(regenerate)
            self.weekly_layout.addWidget(card)
    def edit_quantity(self,item):
        value,ok=QInputDialog.getDouble(self,"Planned quantity","Quantity in grams",item["quantity_grams"],1,5000,1)
        if ok:
            try:self.service.update_quantity(self.user_id,item["plan_item_id"],value); self.load_existing(); self.status.setText("Quantity saved.")
            except Exception as e:self.status.setText(str(e))
    def replace_meal(self,meal):
        try:self._show_daily(self.service.replace_meal(self.user_id,self._date(),meal,granularity=self.active_granularity)); self.status.setText(LABELS[meal]+" was replaced with another eligible food.")
        except Exception as e:self.status.setText(str(e))
    def replace_weekly_meal(self,day,meal):
        try:self.service.replace_meal(self.user_id,day,meal,granularity="weekly"); monday=QDate.fromString(day,"yyyy-MM-dd").addDays(-QDate.fromString(day,"yyyy-MM-dd").dayOfWeek()+1).toString("yyyy-MM-dd"); self._show_week(self.service.get_week(self.user_id,monday)); self.status.setText(LABELS[meal]+" was replaced in the weekly plan.")
        except Exception as e:self.status.setText(str(e))
    def regenerate_weekly_day(self,day):
        try:self.service.regenerate_day(self.user_id,day,"weekly"); monday=QDate.fromString(day,"yyyy-MM-dd").addDays(-QDate.fromString(day,"yyyy-MM-dd").dayOfWeek()+1).toString("yyyy-MM-dd"); self._show_week(self.service.get_week(self.user_id,monday)); self.status.setText("The selected weekly-plan day was regenerated.")
        except Exception as e:self.status.setText(str(e))
