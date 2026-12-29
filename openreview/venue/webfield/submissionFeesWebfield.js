// Webfield component
return {
  component: 'SubmissionFeesViewer',
  version: 1,
  properties: {
    header: {
      title: `${domain.content.subtitle?.value ?? domain.id} Submission Fees`,
      instructions: 'The submission fee of every active submission and the status of its payment. A withdrawn or desk-rejected submission is listed only when a payment was made for its fee.'
    }
  }
}
