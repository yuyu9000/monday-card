#!/bin/sh
# Download the official contest CSV files into data/official (used by the unit tests;
# the Docker build fetches them itself). Source: InterSystems contest setup repository.
set -e
BASE=https://raw.githubusercontent.com/isc-chlangle/sc-developer-contest-setup/main/dataset
DIR="$(cd "$(dirname "$0")/.." && pwd)/data/official"
for f in BOM.csv carriers.csv customers.csv demandPlan.csv inventoryThresholds.csv locations.csv productInventory.csv products.csv purchaseOrderLines.csv purchaseOrders.csv salesOrderLines.csv salesOrders.csv salesShipmentLines.csv salesShipments.csv suppliers.csv supplyShipmentLines.csv supplyShipments.csv; do
  curl -fsSL "$BASE/$f" -o "$DIR/$f"
done
echo "Downloaded $(ls "$DIR"/*.csv | wc -l) files to $DIR"
