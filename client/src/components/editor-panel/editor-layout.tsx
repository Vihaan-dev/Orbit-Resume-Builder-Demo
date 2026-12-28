import { useEffect, useRef, useState } from 'react'
import ResumeSection from './resume-section'
import TemplateStyleBar from './TemplateStyleBar'
import { DndContext, type DragEndEvent } from '@dnd-kit/core'
import {
    SortableContext,
    verticalListSortingStrategy,
    arrayMove,
} from '@dnd-kit/sortable'
import './editor-layout.css'
import { Pencil } from 'lucide-react'
import { SAMPLE_PROJECT_PROMPT } from '../../lib/demoGuide'
import type { Resume, SectionEntry } from '../../types/resume'
import type {
    LocalSection,
    LocalEntry,
} from '../../types/editor-panel/local-state'
import { toLocalSection } from '../../types/editor-panel/local-state'
import {
    updateSection,
    addEntry,
    getResume,
    base64ToPdfBlobUrl,
} from '../../lib/api'
import type { Project } from '../../types/editor-panel/repos'

// Maps section_type key → short label used in "Experience 1", "Project 2" etc.
const ITEM_LABELS: Record<string, string> = {
    header: 'Header',
    education: 'Education',
    professional_experience: 'Experience',
    key_projects: 'Project',
    technical_skills: 'Skill',
    courses: 'Course',
    positions_of_responsibility: 'PoR',
    scholastic_achievements: 'Achievement',
}



function getItemLabel(sectionTypeKey: string): string {
    return ITEM_LABELS[sectionTypeKey] ?? sectionTypeKey
}

// function projectToLocalEntry(project: Project): LocalEntry {
//     return {
//         id: crypto.randomUUID(),
//         order: 1,
//         rawInput: project.readme,
//         content: '',
//         generationStatus: `${project.generation ? 'done': 'pending'}` ,
//         isCollapsed: true
//     }
// }

function initialSections(resume: Resume): LocalSection[] {
    return resume.sections.map((section) => {
        const local = toLocalSection(section)
        if (import.meta.env.VITE_ORBIT_DEMO === 'true' && section.sectionType.key === 'key_projects') {
            return {
                ...local,
                isCollapsed: false,
                entries: local.entries.map((entry, index) => ({ ...entry, isCollapsed: index !== 0 })),
            }
        }
        return local
    })
}

interface EditorPanelProps {
    resume: Resume
    onTitleSave: (title: string) => Promise<void>
    onRenderRequest: () => void
    onPdfUpdate?: (pdfBlobUrl: string, latex: string) => void
    onResumeUpdate?: (updatedResume: Resume) => void
    onRenderStatusChange?: (
        status: 'idle' | 'loading' | 'success' | 'error'
    ) => void
}

const EditorPanel = ({
    resume,
    onTitleSave,
    onRenderRequest,
    onPdfUpdate = () => {},
    onResumeUpdate = () => {},
    onRenderStatusChange = () => {},
}: EditorPanelProps) => {
    const [sections, setSections] = useState<LocalSection[]>(() =>
        initialSections(resume)
    )
    const sectionResumeId = useRef(resume.id)
    const lastOpenedEntryBySection = useRef(new Map<string, string>())
    const [copyStatus, setCopyStatus] = useState('')
    const [guideStep, setGuideStep] = useState<'start' | 'projects' | 'added'>('start')
    const [fileName, setFileName] = useState(resume.title)
    const [isSectionReorderEnabled, setSectionReorderEnabled] = useState(false)

    // Sync title when resume prop changes (e.g., after patch)
    useEffect(() => {
        setFileName(resume.title)
    }, [resume.title])

    // Re-initialize sections when switching resume or when template changes
    useEffect(() => {
        setSections((previous) => {
            if (sectionResumeId.current !== resume.id) {
                sectionResumeId.current = resume.id
                return initialSections(resume)
            }
            return resume.sections.map((section) => {
                const local = toLocalSection(section)
                const old = previous.find((s) => s.id === section.id)
                return old ? {
                    ...local,
                    isCollapsed: old.isCollapsed,
                    entries: local.entries.map((entry) => ({
                        ...entry,
                        isCollapsed: old.entries.find((e) => e.id === entry.id)?.isCollapsed ?? true,
                    })),
                } : local
            })
        })
    }, [resume.id, resume.template.key, resume.updatedAt, resume.sections])

    useEffect(() => {
        lastOpenedEntryBySection.current.clear()
    }, [resume.id])

    const handleFileNameBlur = async () => {
        const trimmed = fileName.trim()
        if (!trimmed) {
            setFileName(resume.title)
            return
        }
        if (trimmed === resume.title) return
        setFileName(trimmed)
        try {
            await onTitleSave(trimmed)
        } catch {
            setFileName(resume.title)
        }
    }

    const handleSectionCollapse = (sectionId: string) => {
        setSections((prev) =>
            prev.map((section) => {
                if (section.id !== sectionId) return section
                if (!section.isCollapsed) {
                    return { ...section, isCollapsed: true }
                }

                const rememberedEntryId =
                    lastOpenedEntryBySection.current.get(sectionId)
                const preferredEntry =
                    section.entries.find(
                        (entry) => entry.id === rememberedEntryId
                    ) ?? section.entries[0]

                if (preferredEntry) {
                    lastOpenedEntryBySection.current.set(
                        sectionId,
                        preferredEntry.id
                    )
                }

                return {
                    ...section,
                    isCollapsed: false,
                    entries: section.entries.map((entry) => ({
                        ...entry,
                        isCollapsed: entry.id !== preferredEntry?.id,
                    })),
                }
            })
        )
    }

    const handleEntryExpanded = (sectionId: string, entryId: string) => {
        lastOpenedEntryBySection.current.set(sectionId, entryId)
    }

    const collapseAll = () => {
        setSections((prev) =>
            prev.map((s) => ({
                ...s,
                isCollapsed: true,
                entries: s.entries.map((e) => ({ ...e, isCollapsed: true })),
            }))
        )
    }

    const handleEntriesChanged = (sectionId: string, entries: LocalEntry[]) => {
        setSections((prev) =>
            prev.map((s) => (s.id === sectionId ? { ...s, entries } : s))
        )
    }

    const handleEntryUpdated = (sectionId: string, updated: SectionEntry) => {
        setSections((prev) =>
            prev.map((s) => {
                if (s.id !== sectionId) return s
                return {
                    ...s,
                    entries: s.entries.map((e) =>
                        e.id === updated.id ? { ...e, ...updated } : e
                    ),
                }
            })
        )
    }

    const handleSectionDragEnd = (event: DragEndEvent) => {
        window.LAST_DND_TIME = Date.now()
        const { active, over } = event
        if (!over || active.id === over.id) return

        const oldIndex = sections.findIndex(
            (s) => `section-${s.id}` === active.id
        )
        const newIndex = sections.findIndex(
            (s) => `section-${s.id}` === over.id
        )
        const reordered = arrayMove(sections, oldIndex, newIndex)
        setSections(reordered)

        // Persist new order to server (optimistic — fire and forget)
        reordered.forEach((section, idx) => {
            updateSection(resume.id, section.id, { order: idx }).catch(
                console.error
            )
        })
    }

    // const handleImportRepos = (sectionKey: string, importedRepos: Project[]) => {
    //     console.log(importedRepos)

    //     // need to process the repos to match the sectionType
    //     // assume processedRepos is the const which contains
    //     // the data after processing to match datatpye of Section
    //     const processedRepos = importedRepos.map(projectToLocalEntry)

    //     setSections(prev =>
    //         prev.map(section => {
    //             if(section.sectionType.key !== sectionKey) return section;

    //             return {
    //                 ...section,

    //                 entries: [
    //                     ...section.entries,
    //                     ...processedRepos
    //                 ]
    //             }
    //         })

    //     )
    // }

    const handleImportRepos = async (
        sectionKey: string,
        importedRepos: Project[]
    ) => {
        const section = sections.find((s) => s.sectionType.key === sectionKey)

        if (!section) {
            console.error(`Section not found: ${sectionKey}`)
            return
        }

        const createdEntries: LocalEntry[] = []

        try {
            for (const project of importedRepos) {
                const entry = await addEntry(
                    resume.id,
                    section.id,
                    project.readme ?? ''
                )

                createdEntries.push({
                    ...entry,
                    isCollapsed: false,
                })
            }

            setSections((prev) =>
                prev.map((s) =>
                    s.id === section.id
                        ? {
                              ...s,
                              entries: [...s.entries, ...createdEntries],
                          }
                        : s
                )
            )
        } catch (error) {
            console.error(
                '[EditorPanel] Failed to save imported projects:',
                error
            )
        }
    }

    const navigateToSection = (id: string) => {
        if (sections.find((section) => section.id === id)?.sectionType.key === 'key_projects') {
            setGuideStep((step) => step === 'added' ? step : 'projects')
        }
        setSections((previous) => previous.map((section) => ({
            ...section,
            isCollapsed: section.id !== id,
            entries: section.entries.map((entry, index) => ({
                ...entry, isCollapsed: section.id !== id || index !== 0,
            })),
        })))
        document.getElementById(`orbit-section-${id}`)?.scrollIntoView({
            behavior: 'smooth', block: 'start',
        })
    }

    return (
        <div className={import.meta.env.VITE_ORBIT_DEMO === 'true' ? 'orbit-editor-layout' : undefined}>
            {import.meta.env.VITE_ORBIT_DEMO === 'true' && (
                <aside className="orbit-section-sidebar">
                    <nav aria-label="Resume sections">
                        <div className="orbit-guide-card">
                            <div className="orbit-guide-eyebrow">Quick tour</div>
                            {guideStep === 'start' && <>
                                <strong>Try adding a project</strong>
                                <p>Open Key Projects to explore the editor.</p>
                                <button type="button" className="orbit-guide-action" onClick={() => {
                                    const project = sections.find((section) => section.sectionType.key === 'key_projects')
                                    if (project) navigateToSection(project.id)
                                }}>Open Key Projects →</button>
                            </>}
                            {guideStep === 'projects' && <>
                                <strong>Add a project</strong>
                                <p>Choose + Add Project, then Create Manually. We’ll provide sample notes.</p>
                            </>}
                            {guideStep === 'added' && <>
                                <strong>Try the sample prompt</strong>
                                <p>Edit the prefilled notes in your new project, then select Generate.</p>
                                <p className="orbit-guide-sample">{SAMPLE_PROJECT_PROMPT}</p>
                                <button type="button" onClick={async () => {
                                    try {
                                        await navigator.clipboard.writeText(SAMPLE_PROJECT_PROMPT)
                                        setCopyStatus('Copied')
                                    } catch {
                                        setCopyStatus('Select the text to copy it.')
                                    }
                                }}>Copy prompt</button>
                                <span role="status">{copyStatus}</span>
                            </>}
                        </div>
                        <div className="orbit-sidebar-heading">Sections</div>
                        {sections.map((section) => (
                            <button key={section.id} type="button"
                                onClick={() => navigateToSection(section.id)}
                                className={!section.isCollapsed ? 'selected' : ''}>
                                {section.sectionType.displayName}
                            </button>
                        ))}

                    </nav>
                </aside>
            )}
        <div className="editor-panel">
            <TemplateStyleBar
                resume={resume}
                onPdfUpdate={onPdfUpdate}
                onResumeUpdate={onResumeUpdate}
                onSectionsChange={(newSections) =>
                    setSections(newSections.map(toLocalSection))
                }
                onRenderStatusChange={onRenderStatusChange}
                onRefitApplied={async (result) => {
                    const updated = await getResume(resume.id)
                    setSections(updated.sections.map(toLocalSection))
                    onResumeUpdate(updated)
                    if (result.pdf)
                        onPdfUpdate(
                            base64ToPdfBlobUrl(result.pdf),
                            result.latex ?? ''
                        )
                }}
            />

            <div className="resume-header">
                <textarea
                    className="file-name-input"
                    value={fileName}
                    maxLength={32}
                    rows={1}
                    onChange={(event) => {
                        const value = event.target.value.replace(/\n/g, '')
                        setFileName(value)
                    }}
                    onBlur={handleFileNameBlur}
                />

                <button
                    className={`section-reorder-button ${isSectionReorderEnabled ? 'save' : 'edit'}`}
                    onClick={() => {
                        if (!isSectionReorderEnabled) collapseAll()
                        setSectionReorderEnabled((prev) => !prev)
                    }}
                >
                    <>
                        {!isSectionReorderEnabled && (
                            <Pencil className="lucide-button-icon" />
                        )}
                        <span>
                            {isSectionReorderEnabled
                                ? 'Save'
                                : 'Reorder Sections'}{' '}
                        </span>
                    </>
                </button>
            </div>

            <div className="resume-section panel-visible">
                <DndContext onDragEnd={handleSectionDragEnd}>
                    <SortableContext
                        items={sections.map((s) => `section-${s.id}`)}
                        strategy={verticalListSortingStrategy}
                    >
                        {sections.map((section) => (
                            <ResumeSection
                                key={section.id}
                                section={section}
                                isSectionReorderEnabled={
                                    isSectionReorderEnabled
                                }
                                resumeId={resume.id}
                                profileDefaults={resume.profileDefaults}
                                itemLabel={getItemLabel(
                                    section.sectionType.key
                                )}
                                onSectionCollapse={(id) => {
                                    if (section.sectionType.key === 'key_projects' && section.isCollapsed) {
                                        setGuideStep((step) => step === 'added' ? step : 'projects')
                                    }
                                    handleSectionCollapse(id)
                                }}
                                onProjectAdded={() => setGuideStep('added')}
                                onEntriesChanged={handleEntriesChanged}
                                onEntryExpanded={handleEntryExpanded}
                                onEntryUpdated={handleEntryUpdated}
                                onRenderRequest={onRenderRequest}
                                onImportRepos={handleImportRepos}
                            />
                        ))}
                    </SortableContext>
                </DndContext>
            </div>
        </div>
        </div>
    )
}

export default EditorPanel
