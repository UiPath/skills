// @decompiled-from caseplan.case sha256:2e9a7cef3fb49e6a9fc07a9ae171626039977907cbf741972a845d47a6900402 plan=32031cf627d9f84fb96389fb5f318f91e4090208dd3ca78bda25997e48657818
import { casePlan, rule, manualTrigger, timerTrigger, eventTrigger, jsonSchema, escalation, toUser, toGroup, preserveCaseJson } from "@uipath/maestro-builder-sdk/case";

const trigger1 = manualTrigger();

const caseDefinition = casePlan("case-eyw0itPjOv")
  .schemaVersion("32.0.4")
  .name("intake")
  .identifier("MSTM")
  .taskExitRules()
  .caseEntity("Intake", {
    key: "52d8a5de-d30c-4410-8ee4-4594fe74bed2",
    bindings: { entity: "bs3mWrbZL", folder: "bmaqQSqay" },
    fields: {
      Case: [
        { name: "Status", type: "text", length: 256 },
      ],
    },
  })
  .var("amount", "double", "100")
  .var("docsResult", "object", "{}")
  .var("payResult", "object", "{}")
  .trigger(trigger1)
  .stage("Review", s => s
    .required()
    .entryWhen(rule("case-entered"), { displayName: "Review entry" })
    .task("Collect Docs", t => t
      .script("\n  return { collected: true, amount: vars.amount };\n")
      .outputs({ docsResult: { source: "=result.response", type: "jsonSchema" }, dataFabric_3cc688cf: { assign: "{\"CommentId\":\"=js:'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function (c) { var r = (Math.random() * 16) | 0; return (c === 'x' ? r : (r & 0x3) | 0x8).toString(16); })\",\"Comment\":\"Docs collected\",\"CaseId\":\"=metadata.ExternalId\"}", type: "json" } })
      .entityWrite("IntakeCase", "update", { Status: "Docs collected" })
      .required()
      .entryWhen(rule("current-stage-entered"), { displayName: "Collect Docs entry" })
    )
    .exitWhen(rule("required-tasks-completed"), { displayName: "Review complete", marksStageComplete: true })
  )
  .stage("Payout", s => s
    .required()
    .entryWhen(rule("selected-stage-completed", { stage: "Review", expression: '=vars.IntakeCase.CaseStatus == "Docs collected"' }), { displayName: "Payout entry" })
    .task("Pay Claim", t => t
      .script("\n  return { paid: vars.amount };\n")
      .outputs({ payResult: { source: "=result.response", type: "jsonSchema" } })
      .required()
      .entryWhen(rule("current-stage-entered"), { displayName: "Pay Claim entry" })
    )
    .exitWhen(rule("required-tasks-completed"), { displayName: "Payout complete", marksStageComplete: true })
  )
  .completeWhen(rule("required-stages-completed"), { displayName: "Case complete" })
  .build();

export default preserveCaseJson(caseDefinition, {"identities":{"stages":[{"label":"Review","id":"Stage_juaCZX","tasks":[[{"name":"Collect Docs","id":"tw3vd1PdD","entryConditions":[{"id":"Condition_zPPEmd","rules":[[{"id":"Rule_VeegLS"}]]}],"inputs":[{"name":"vars"},{"name":"metadata"}],"outputs":[{"name":"scriptResponse","id":"scriptResponse"},{"name":"Error","id":"error"},{"name":"Create IntakeCaseComment","var":"dataFabric_3cc688cf","custom":true,"customRow":{"source":"{\"CommentId\":\"=js:'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function (c) { var r = (Math.random() * 16) | 0; return (c === 'x' ? r : (r & 0x3) | 0x8).toString(16); })\",\"Comment\":\"Docs collected\",\"CaseId\":\"=metadata.ExternalId\"}","type":"json","var":"dataFabric_3cc688cf","set":{"body":{"$schema":"http://json-schema.org/draft-07/schema#","type":"object","properties":{"CommentId":{"type":"string","title":"Comment Id","description":"","x-isPrimaryKey":true},"CaseId":{"type":"string","title":"Case Id","description":"","x-isForeignKey":true,"x-referenceEntity":"IntakeCase"},"CaseDocumentId":{"type":"string","title":"Case Document Id","description":""},"ParentCommentId":{"type":"string","title":"Parent Comment Id","description":""},"Comment":{"type":"string","title":"Comment","description":""},"Type":{"type":"string","title":"Type","description":""}},"required":["CommentId","CaseId","Comment"]},"target":"=datafabric[bindings.bs3mWrbZL?folderPath=bindings.bmaqQSqay][\"qes:{\"selectedFields\":[\"CommentId\",\"Comment\",\"CaseId\"]}\"].IntakeCaseComment","action":"create","entitytype":"casecomment","primarykey":"CommentId","referencekey":"CaseId","reference":{"referenceType":"dataFabric","expression":"=datafabric[bindings.bs3mWrbZL?folderPath=bindings.bmaqQSqay][\"qes:{\"selectedFields\":[\"CommentId\",\"Comment\",\"CaseId\"]}\"].IntakeCaseComment","entity":"bs3mWrbZL","folder":"bmaqQSqay","queryMode":"qes","query":{"selectedFields":["CommentId","Comment","CaseId"]},"resourceKey":"52d8a5de-d30c-4410-8ee4-4594fe74bed2"}},"omit":["value","elementId"]}},{"name":"Update IntakeCase","var":"dataFabric_3354a568","entityWrite":true,"source":"{\"Status\":\"Docs collected\"}"}]}]],"entryConditions":[{"id":"Condition_P4vT3V","rules":[[{"id":"Rule_3KKLrI"}]]}],"exitConditions":[{"id":"Condition_pEPaZG","rules":[[{"id":"Rule_zXOIPd"}]]}],"slaRules":[]},{"label":"Payout","id":"Stage_3zH2x7","tasks":[[{"name":"Pay Claim","id":"tfl01n5j6","entryConditions":[{"id":"Condition_ooqvdO","rules":[[{"id":"Rule_gSRhxP"}]]}],"inputs":[{"name":"vars"},{"name":"metadata"}],"outputs":[{"name":"scriptResponse","id":"scriptResponse2"},{"name":"Error","id":"error2"}]}]],"entryConditions":[{"id":"Condition_x2tuzW","rules":[[{"id":"Rule_RmfnEO"}]]}],"exitConditions":[{"id":"Condition_DYdy0M","rules":[[{"id":"Rule_36ZUuw"}]]}],"slaRules":[]}],"caseExitRules":[{"id":"Condition_XhGs8y","rules":[[{"id":"Rule_d8Ivvu"}]]}],"variables":{"inputs":[],"outputs":[],"inputOutputs":[{"name":"amount","id":"amount"},{"name":"docsResult","id":"docsResult"},{"name":"payResult","id":"payResult"},{"name":"IntakeCase","id":"IntakeCase"},{"name":"IntakeCaseComment","id":"IntakeCaseComment"},{"name":"IntakeCaseDocument","id":"IntakeCaseDocument"}]}},"topLevel":{"caseRules":{"$ref":"case-deterministic-rules.json","hash":"0ef6ef02a8c1d3"}},"metadata":{"caseBpmnConsolidatedCycle":true,"caseExecutionTaskErrorHandling":true,"caseExecutionUsesSequentialTaskGroups":true,"caseExecutionUsesSequentialTaskGroupEntryConditions":true,"caseRuntimeBlock":true,"intsvcActivityConfig":"v2"},"nodeOrder":["trigger_1","Stage_juaCZX","Stage_3zH2x7"],"layout":{"nodes":{"trigger_1":{"style":{"width":96,"height":96},"measured":{"width":96,"height":96},"width":96,"height":96,"position":{"x":160,"y":208}},"Stage_juaCZX":{"style":{"width":304},"measured":{"width":304,"height":208},"width":304,"position":{"x":320,"y":224}},"Stage_3zH2x7":{"style":{"width":304},"measured":{"width":304,"height":208},"width":304,"position":{"x":688,"y":224}}}},"nodeFields":{"Stage_juaCZX":{"domAttributes":{"aria-describedby":"stage-keyboard-help-84cccf8e-04b2-4191-b278-700942b62a62"}}},"triggerDataFields":[{"isInvalidDropTarget":false,"isPendingParent":false}],"manualTriggerServiceTypeNone":[0],"omitStagePositions":["Review","Payout"],"variableOrder":{"inputOutputs":["amount","docsResult","payResult","IntakeCase","IntakeCaseComment","IntakeCaseDocument"]}});
