const lang=document.querySelector('section').lang;
const note=document.querySelector('#note');
class TextToSpeechProvider {
 speak(){
 const synth=window.speechSynthesis;
 const voice=synth?.getVoices().find(v=>v.localService && v.lang.startsWith(lang));
 if(!voice){note.textContent='No local voice for this language. Please read the prompt.';return}
 const u=new SpeechSynthesisUtterance(document.querySelector('#prompt').textContent);
 u.voice=voice;u.lang=voice.lang;synth.speak(u);
 }
}
document.querySelector('#listen').onclick=()=>new TextToSpeechProvider().speak();
const mic=document.querySelector('#mic');
if(mic)mic.onclick=async()=>{
 if(mic.recorder?.state==='recording'){mic.recorder.stop();return}
 if(!document.querySelector('#permission').checked){note.textContent='Please confirm voice consent first.';return}
 let stream;
 try{
 mic.disabled=true;
 stream=await navigator.mediaDevices.getUserMedia({audio:true});
 const recorder=new MediaRecorder(stream,{mimeType:'audio/webm'});
 mic.recorder=recorder;
 recorder.ondataavailable=async e=>{
 stream.getTracks().forEach(t=>t.stop());mic.disabled=true;mic.textContent='Transcribing…';
 try{
 const body=new FormData();body.append('audio',e.data,'speech.webm');body.append('consent','yes');if(location.pathname==='/checkin/')body.append('scope','checkin');
 const response=await fetch('/voice/',{method:'POST',body,headers:{'X-CSRFToken':document.querySelector('[name=csrfmiddlewaretoken]').value}});
 if(!response.ok)throw Error();
 document.querySelector('#answer').value+=' '+(await response.json()).text;
 note.textContent='Please correct the transcript before submitting.';
 }catch{note.textContent='Transcription unavailable. Please type your reply.'}
 finally{mic.disabled=false;mic.textContent='Record reply'}
 };
 recorder.start();mic.disabled=false;mic.textContent='Stop recording';
 setTimeout(()=>{if(recorder.state==='recording')recorder.stop()},25000);
 }catch{stream?.getTracks().forEach(t=>t.stop());mic.disabled=false;note.textContent='Microphone unavailable. Please type.'}
};