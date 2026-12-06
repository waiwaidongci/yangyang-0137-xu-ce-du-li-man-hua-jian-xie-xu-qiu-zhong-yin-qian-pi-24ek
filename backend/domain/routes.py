from fastapi import APIRouter

from domain import edition_routes, forecast_routes, press_routes, sales_routes

router = APIRouter()
for module in (edition_routes, sales_routes, forecast_routes, press_routes):
    router.include_router(module.router)
