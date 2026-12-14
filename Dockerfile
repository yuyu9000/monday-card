# Monday Card on InterSystems Supply Chain Orchestrator (Community Edition)
FROM containers.intersystems.com/intersystems/supplychainorchestrator-community:2026.1-1.7.3

USER root
COPY --chown=irisowner:irisowner python /opt/mondaycard/python
COPY --chown=irisowner:irisowner src    /opt/mondaycard/src
COPY --chown=irisowner:irisowner data   /opt/mondaycard/data
# official contest dataset, fetched from the organizers' setup repository (not stored here)
ADD --chown=irisowner:irisowner \
    https://raw.githubusercontent.com/isc-chlangle/sc-developer-contest-setup/main/dataset/BOM.csv \
    https://raw.githubusercontent.com/isc-chlangle/sc-developer-contest-setup/main/dataset/carriers.csv \
    https://raw.githubusercontent.com/isc-chlangle/sc-developer-contest-setup/main/dataset/customers.csv \
    https://raw.githubusercontent.com/isc-chlangle/sc-developer-contest-setup/main/dataset/demandPlan.csv \
    https://raw.githubusercontent.com/isc-chlangle/sc-developer-contest-setup/main/dataset/inventoryThresholds.csv \
    https://raw.githubusercontent.com/isc-chlangle/sc-developer-contest-setup/main/dataset/locations.csv \
    https://raw.githubusercontent.com/isc-chlangle/sc-developer-contest-setup/main/dataset/productInventory.csv \
    https://raw.githubusercontent.com/isc-chlangle/sc-developer-contest-setup/main/dataset/products.csv \
    https://raw.githubusercontent.com/isc-chlangle/sc-developer-contest-setup/main/dataset/purchaseOrderLines.csv \
    https://raw.githubusercontent.com/isc-chlangle/sc-developer-contest-setup/main/dataset/purchaseOrders.csv \
    https://raw.githubusercontent.com/isc-chlangle/sc-developer-contest-setup/main/dataset/salesOrderLines.csv \
    https://raw.githubusercontent.com/isc-chlangle/sc-developer-contest-setup/main/dataset/salesOrders.csv \
    https://raw.githubusercontent.com/isc-chlangle/sc-developer-contest-setup/main/dataset/salesShipmentLines.csv \
    https://raw.githubusercontent.com/isc-chlangle/sc-developer-contest-setup/main/dataset/salesShipments.csv \
    https://raw.githubusercontent.com/isc-chlangle/sc-developer-contest-setup/main/dataset/suppliers.csv \
    https://raw.githubusercontent.com/isc-chlangle/sc-developer-contest-setup/main/dataset/supplyShipmentLines.csv \
    https://raw.githubusercontent.com/isc-chlangle/sc-developer-contest-setup/main/dataset/supplyShipments.csv \
    /opt/mondaycard/data/official/
COPY --chown=irisowner:irisowner kpi    /opt/mondaycard/kpi
COPY --chown=irisowner:irisowner web    /opt/mondaycard/web
COPY --chown=irisowner:irisowner iris.script /opt/mondaycard/iris.script

USER irisowner
# compile the classes, create the web apps, load the contest data into SC_Data.*,
# create the SCO KPI and the hourly humidity task, all at build time
RUN iris start IRIS \
 && iris session IRIS < /opt/mondaycard/iris.script \
 && iris stop IRIS quietly
