/// Hourly Task Manager job: checks the 72-hour humidity forecast for the
/// CrunchCo warehouse and opens or closes the SCO Issue MC-HUMIDITY-LOC-WARE-001.
Class MondayCard.HumidityTask Extends %SYS.Task.Definition
{

Parameter TaskName = "MondayCard humidity check";

/// recorded (default, contest "today" = 11 Dec 2026) or live (Open-Meteo forecast)
Property Mode As %String [ InitialExpression = "recorded" ];

Method OnTask() As %Status
{
  set json = ##class(MondayCard.API).Py("humidity_act", ..Mode)
  quit $select(json["""error""":$$$ERROR($$$GeneralError, json), 1:$$$OK)
}

}
