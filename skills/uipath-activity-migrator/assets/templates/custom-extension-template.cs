// A custom extension for the UiPath Activity Migrator: entry point, rules and one workflow step.
// Replace every <PLACEHOLDER>, then write the body of TryMigrate. Nothing else needs to change.
using System.Activities;
using System.Activities.Expressions;
using System.Activities.Presentation;
using System.Activities.Presentation.Model;
using System.IO;
using System.Xaml;
using Microsoft.CodeAnalysis.Sarif;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using UiPath.Migration.Cli.Core;
using UiPath.Upgrade.Cli.Core;
using UiPath.Upgrade.Core;
using UiPath.Upgrade.Core.Attributes;
using UiPath.Upgrade.Core.Morphing;
using UiPath.Workflow.Operations.Common;
using XamlX;
using LogLevel = Microsoft.Extensions.Logging.LogLevel;

namespace <NAMESPACE>
{
    /// <summary>The entry point: public, non-abstract, with a parameterless constructor. It registers the steps.</summary>
    public class MigrationExtension : IUpgradeExtension
    {
        // What --enabled-extensions and --disabled-extensions use and the report shows. Unique within the run.
        public string Name => "<EXTENSION_NAME>";

        public void RegisterServices(IServiceCollection services, IConfiguration configuration)
        {
            services.AddTransient<IStep, MigrationStep>();
        }
    }

    /// <summary>The SARIF rules the step reports under. The prefix keeps them apart from UiPath's rules.</summary>
    public static class MigrationRules
    {
        public static readonly ReportingDescriptor Changed = new()
        {
            Id = "<RULE_PREFIX>-ACTIVITY-CHANGED",
            Name = "<What the step changed, in a few words>",
            ShortDescription = new MultiformatMessageString { Text = "<What was changed and why>" },
            DefaultConfiguration = new ReportingConfiguration { Level = FailureLevel.Note },
        };

        public static readonly ReportingDescriptor ManualFix = new()
        {
            Id = "<RULE_PREFIX>-MANUAL-FIX",
            Name = "<What a person has to fix>",
            ShortDescription = new MultiformatMessageString { Text = "<What the step cannot decide, and what to do by hand>" },
            // Warning, like the built-in migrations' action items: an error would mark the whole workflow failed.
            DefaultConfiguration = new ReportingConfiguration { Level = FailureLevel.Warning },
        };
    }

    /// <summary>
    /// Runs once per workflow, before ProjectCopy (the last step): the workflows are loaded, and what it changes is
    /// what upgrade saves. analyze runs it too, without saving, so its report lists what an upgrade would change.
    /// </summary>
    [StepExecutionOrder(KnownStep.ProjectCopy)]
    public class MigrationStep : WorkflowStepBase
    {
        // The activity's full CLR type name: the XAML element name in the namespace its xmlns prefix maps to.
        private const string ActivityType = "<ACTIVITY_TYPE>";

        private readonly IActivityTypeMorphingService _morphingService;

        public MigrationStep(IActivityTypeMorphingService morphingService, ILogger<MigrationStep> logger)
            : base(logger)
        {
            _morphingService = morphingService;
        }

        protected override Task OnProcessWorkflowFile(IUpgradeContext context, IWorkflowContainer workflow, CancellationToken ct = default)
        {
            // A workflow that failed to load is already reported by the migrator.
            if (workflow.ActivityBuilder?.Implementation == null)
            {
                return Task.CompletedTask;
            }

            var treeManager = new ModelTreeManager(new EditingContext());
            treeManager.Load(workflow.ActivityBuilder);
            var root = treeManager.Root?.Properties["Implementation"]?.Value;
            if (root == null)
            {
                return Task.CompletedTask;
            }

            // Parents come before their children; reversed, a replacement never moves an activity still to visit.
            var matches = root.GetActivitiesDFS(item => item.ItemType.FullName == ActivityType).Reverse().ToList();
            var added = new List<ModelItem>();
            var changed = false;
            foreach (var item in matches)
            {
                changed |= TryMigrate(item, workflow, added);
            }

            if (added.Count > 0)
            {
                // New activity types need their namespace and assembly in the workflow's imports and references.
                _morphingService.UpdateNamespacesAndAssemblyReferences(workflow.ActivityBuilder, added);
            }

            if (changed || added.Count > 0)
            {
                // What upgrade saves is the workflow's XAML document: write the changed tree back to it.
                using var writer = new StringWriter();
                XamlServices.Save(writer, root.GetCurrentValue());
                workflow.XamlDocument = XamlParser.Parse(writer.ToString());
            }

            return Task.CompletedTask;
        }

        /// <summary>
        /// Migrates one matching activity; true when it changed the tree in place.
        /// Change a property: item.Properties["Name"].SetValue(...).
        /// Replace the activity: build the new instance, copy the old one's display name, annotation and id with
        /// _morphingService.CopyCommonProperties(old, replacement, copyDisplayName: true, copyAnnotations: true, copyIdRef: true),
        /// then add _morphingService.MorphModelItem(item, replacement) to <paramref name="added"/>; null means it was not
        /// replaced: report that.
        /// Report every change under MigrationRules.Changed, and whatever a person must decide under MigrationRules.ManualFix.
        /// </summary>
        private bool TryMigrate(ModelItem item, IWorkflowContainer workflow, List<ModelItem> added)
        {
            var displayName = item.Properties["DisplayName"]?.ComputedValue as string ?? item.ItemType.Name;
            // <THE_MIGRATION_RULE>
            Report(LogLevel.Information, $"<What changed on '{displayName}'>", workflow.RelativePath, rule: MigrationRules.Changed);
            return false;
        }

        /// <summary>The value of an argument set to a constant (a Literal), or null for one bound to an expression.</summary>
        private static object? LiteralValue(object? argument)
        {
            var expression = (argument as Argument)?.Expression;
            var type = expression?.GetType();
            return type is { IsGenericType: true } && type.GetGenericTypeDefinition() == typeof(Literal<>)
                ? type.GetProperty(nameof(Literal<object>.Value))!.GetValue(expression)
                : null;
        }
    }
}
