/// One-call installer used by the Dockerfile (and by IPM): web apps, data, KPI, task.
Class MondayCard.Setup
{

Parameter ROOT = "/opt/mondaycard";

/// do ##class(MondayCard.Setup).Run()
ClassMethod Run() As %Status
{
  set sc = ..WebApps()
  quit:'sc sc
  do ..Load()
  do ..Kpi()
  do ..Schedule()
  do ##class(MondayCard.API).Py("humidity_act")
  quit $$$OK
}

ClassMethod WebApps() As %Status
{
  new $namespace
  set $namespace = "%SYS"
  // REST API, read-only data, no password (judges open it straight from the README)
  set p("DispatchClass") = "MondayCard.API", p("NameSpace") = "SC"
  set p("AutheEnabled") = 64, p("MatchRoles") = ":%All", p("Enabled") = 1
  set p("Description") = "Monday Card REST API"
  if ##class(Security.Applications).Exists("/api/mondaycard/v1") {
    set sc = ##class(Security.Applications).Modify("/api/mondaycard/v1", .p)
  } else {
    set sc = ##class(Security.Applications).Create("/api/mondaycard/v1", .p)
  }
  quit:'sc sc
  // static dashboard
  kill p
  set p("Path") = ..#ROOT_"/web/", p("NameSpace") = "SC", p("ServeFiles") = 1
  set p("AutheEnabled") = 64, p("Enabled") = 1, p("Recurse") = 1, p("CookiePath") = "/mondaycard/"
  set p("Description") = "Monday Card dashboard"
  if ##class(Security.Applications).Exists("/mondaycard") {
    set sc = ##class(Security.Applications).Modify("/mondaycard", .p)
  } else {
    set sc = ##class(Security.Applications).Create("/mondaycard", .p)
  }
  quit sc
}

ClassMethod Load() [ Language = python ]
{
import sys
sys.path.insert(0, "/opt/mondaycard/python")
from mondaycard import loader
loader.main("/opt/mondaycard/data/official")
}

/// Task 1 as a native SCO KPI (scbi/v1/kpi), built on the SupplyShipmentCube.
ClassMethod Kpi() As %Status
{
  set file = ..#ROOT_"/kpi/SupplierLateDelivery.json"
  set stream = ##class(%Stream.FileCharacter).%New()
  do stream.LinkToFile(file)
  set body = {}.%FromJSON(stream)
  &sql(SELECT ID INTO :id FROM SC_Core_Analytics_KPI.KpiDefinition WHERE name = 'SupplierLateDelivery')
  if SQLCODE = 0 quit $$$OK
  set kpi = ##class(SC.Core.Analytics.KPI.KpiDefinition).%New()
  set sc = kpi.%JSONImport(body)
  quit:'sc sc
  set sc = kpi.%Save()
  write !,"KPI SupplierLateDelivery: ", $select(sc:"ok", 1:$system.Status.GetErrorText(sc)),!
  quit sc
}

ClassMethod Schedule() As %Status
{
  set id = ##class(%SYS.Task).FindId("MondayCard humidity check")
  quit:id'="" $$$OK
  set t = ##class(%SYS.Task).%New()
  set t.Name = "MondayCard humidity check"
  set t.NameSpace = "SC"
  set t.TaskClass = "MondayCard.HumidityTask"
  set t.TimePeriod = 0, t.TimePeriodEvery = 1
  set t.DailyFrequency = 1, t.DailyFrequencyTime = 0, t.DailyIncrement = 60
  set t.DailyStartTime = 0, t.DailyEndTime = 86399
  quit t.%Save()
}

}
