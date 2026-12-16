<!--skill-flavor:annotate-digitize:start-->
`Data.Warnings` names each document the download gave no digitization for. Studio Web cannot start a digitization run here: annotate those documents from their pages, and name them in the report.
<!--skill-flavor:annotate-digitize:end-->

<!--skill-flavor:annotate-value-forms:start-->
`uipath-python-idp` does not run in Studio Web, and upload is refused here anyway. Skip `conventions` and `normalize`: write each value by its field's instructions in `schema.json` and the [rules for every value](#rules-for-every-value), and tell the user the values were not normalized. Committing needs `uip` outside Studio Web, where both commands run.
<!--skill-flavor:annotate-value-forms:end-->
