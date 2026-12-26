"""The requests and the checks of each: request folder, process name, checks."""

from __future__ import annotations

from . import needs_1, needs_2, needs_3, needs_4, needs_5, needs_6

NAMES = {
    needs_1: {
        "backup": "LedgerBackupNightly",
        "bewerbung": "Bewerbungen",
        "catering": "CateringOrder",
        "claims": "ClaimHandling",
        "clinic": "PatientMessages",
        "damages": "GuestDamages",
        "delivery": "DeliveryNotes",
        "grants": "GrantApplications",
        "joiner": "NewColleague",
        "lease": "LeaseRenewal",
        "meters": "MeterReadings",
        "payslips": "MonthlyPayslips",
        "quotes": "FreightQuotes",
        "refund": "WebsiteRefunds",
        "sanctions": "SanctionsCheck",
        "spend": "SpendRequests",
        "trip": "TripBooking",
    },
    needs_2: {
        "bakery": "BakeryLabels",
        "colis": "ColisPerdus",
        "credit": "CreditCheck",
        "leak": "WaterLeaks",
        "packing": "OrderPacking",
        "permit": "PermitRenewal",
        "returns": "ShoeReturns",
        "statements": "RentStatements",
    },
    needs_3: {
        "address": "AddressCheckProcess",
        "course": "CourseBooking",
        "factura": "FacturasProveedores",
        "leads": "LeadCalls",
        "recipe": "RecipeReview",
        "shop": "ShopOrders",
        "stock": "StockCounting",
    },
    needs_4: {
        "fines": "ParkingFines",
        "fridge": "FridgeAlarm",
        "hall": "HallRental",
        "market": "MarketStalls",
        "translate": "Translations",
        "trial": "TrialSignups",
        "vet": "LabSamples",
    },
    needs_5: {
        "book": "BookPickup",
        "flight": "PassengerComplaints",
        "outage": "OutageAlerts",
        "pallet": "DamagedPallets",
        "portrait": "PortraitPhotos",
        "tavolo": "PrenotazioneTavolo",
        "van": "VanRental",
    },
    needs_6: {
        "donation": "Donations",
        "ferias": "PedidosDeFerias",
        "lab": "ReportCoding",
        "recall": "ProductRecall",
        "solar": "SolarQuotes",
        "tools": "ToolLoans",
        "visa": "VisaApplications",
    },
}
REQUESTS = {folder: (name, getattr(module, folder)) for module, names in NAMES.items() for folder, name in names.items()}
