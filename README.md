#plastiapp

create config.json file with these paramaters

{
    "webhookpin": "",
    "xKey": "",
    "ipn-webhook-hooks.slack": "",
    "slackauth": "",
    "mongodbstring":"",
    "lbendpoint": "x1.cardknox.com",
    "allowed_lbendpoints": []
}

Users can only set their LB Endpoint to `x1`, `x2` or `b1.cardknox.com`, or to a host listed in `lbendpoint` or
`allowed_lbendpoints` (optional). The xKey is sent to these hosts, so only list hosts you trust.
