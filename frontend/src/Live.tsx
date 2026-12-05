export default function Live({onUpload}: {onUpload: () => void}) {
  return <section className="page"><h1>Live Camera</h1><p>Camera integration is pending.</p><button onClick={onUpload}>Upload a video instead</button></section>;
}
