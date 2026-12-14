/// Monday Card REST API (web application /api/mondaycard/v1, namespace SC).
/// Every route returns JSON built by the Python package mondaycard (Embedded Python)
/// from the SCO tables SC_Data.*.
Class MondayCard.API Extends %CSP.REST
{

Parameter CONTENTTYPE = "application/json";

Parameter CHARSET = "utf-8";

Parameter HandleCorsRequest = 1;

XData UrlMap [ XMLNamespace = "http://www.intersystems.com/urlmap" ]
{
<Routes>
  <Route Url="/card" Method="GET" Call="Card" />
  <Route Url="/suppliers" Method="GET" Call="Suppliers" />
  <Route Url="/lots/next" Method="GET" Call="NextLot" />
  <Route Url="/lots/next/:product" Method="GET" Call="NextLot" />
  <Route Url="/lots/short" Method="GET" Call="ShortLots" />
  <Route Url="/humidity" Method="GET" Call="Humidity" />
  <Route Url="/humidity/check" Method="POST" Call="HumidityCheck" />
  <Route Url="/orders/late" Method="GET" Call="LateOrders" />
  <Route Url="/revenue" Method="GET" Call="Revenue" />
</Routes>
}

ClassMethod Card() As %Status
{
  quit ..Send(..Py("card"))
}

ClassMethod Suppliers() As %Status
{
  quit ..Send(..Py("suppliers"))
}

/// GET /lots/next?item=PART007[&site=LOC-WARE-001]  or  /lots/next/PART007
ClassMethod NextLot(product As %String = "") As %Status
{
  set:product="" product = $get(%request.Data("item",1), $get(%request.Data("product",1)))
  if product="" {
    set %response.Status = "400 Bad Request"
    quit ..Send("{""error"":""pass ?item=<productId>, for example ?item=PART007""}")
  }
  set json = ..Py("next_lot", product, $get(%request.Data("site",1)))
  set:json["""lot"": null" %response.Status = "404 Not Found"
  quit ..Send(json)
}

ClassMethod ShortLots() As %Status
{
  quit ..Send(..Py("short_lots"))
}

/// GET /humidity[?mode=live]: forecast check, no side effects
ClassMethod Humidity() As %Status
{
  quit ..Send(..Py("humidity_view", $get(%request.Data("mode",1))))
}

/// POST /humidity/check[?mode=live]: same check, opens or closes the SCO Issue
ClassMethod HumidityCheck() As %Status
{
  quit ..Send(..Py("humidity_act", $get(%request.Data("mode",1))))
}

ClassMethod LateOrders() As %Status
{
  quit ..Send(..Py("late_orders"))
}

ClassMethod Revenue() As %Status
{
  quit ..Send(..Py("revenue"))
}

ClassMethod Send(json As %String) As %Status
{
  write json
  quit $$$OK
}

/// Call mondaycard.api.<fn>(*args) and return its JSON string.
ClassMethod Py(fn As %String, args...) As %String [ Language = python ]
{
import sys, json
if "/opt/mondaycard/python" not in sys.path:
    sys.path.insert(0, "/opt/mondaycard/python")
from mondaycard import api
try:
    return getattr(api, fn)(*[a for a in args if a not in (None, "")])
except Exception as e:
    return json.dumps({"error": "%s: %s" % (e.__class__.__name__, e)})
}

}
