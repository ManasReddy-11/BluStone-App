for(const card of document.querySelectorAll('.poster')){
 const fields=card.querySelector('textarea');
 const link=card.querySelector('.application').href;
 const heading=card.querySelector('h2').textContent;
 const original=fields.value;
 const labels=[
 ['We are hiring','ನಾವು ನೇಮಕ ಮಾಡುತ್ತಿದ್ದೇವೆ','हम भर्ती कर रहे हैं'],
 ['Apply for','ಅರ್ಜಿ ಸಲ್ಲಿಸಿ','आवेदन करें'],
 ['Explore this opportunity','ಈ ಅವಕಾಶವನ್ನು ನೋಡಿ','इस अवसर को देखें'],
 ['Open role','ಉದ್ಯೋಗಾವಕಾಶ','रिक्त पद'],
 ['Refer someone for','ಪರಿಚಯಿಸಿ','परिचित को सुझाएँ'],
 ['Walk-in interview','ನೇರ ಸಂದರ್ಶನ','वॉक-इन इंटरव्यू']];
 function draft(){
 const title=labels[card.querySelector('.channel').selectedIndex][card.querySelector('.language').selectedIndex];
 fields.value=[title,heading,original,link].join('\n');
 }
 card.querySelector('.generate').onclick=draft;
 draft();
 card.querySelector('.download').onclick=async()=>{
 const c=document.createElement('canvas'),ctx=c.getContext('2d');
 c.width=1080;
 const lines=[];
 function font(){ctx.font='36px Segoe UI, sans-serif'}
 font();
 for(const line of fields.value.slice(0,3000).split('\n')){
 let current='';
 for(const ch of line){
 if(ctx.measureText(current+ch).width>920){lines.push(current);current=''}
 current+=ch;
 }
 lines.push(current);
 }
 c.height=Math.max(1350,lines.length*56+580);
 ctx.fillStyle='#102c49';ctx.fillRect(0,0,c.width,c.height);
 ctx.fillStyle='#70d4c3';ctx.fillRect(80,74,105,10);
 font();
 lines.forEach((line,i)=>{ctx.fillStyle=i?'#ffffff':'#70d4c3';ctx.fillText(line,80,160+i*56)});
 const qr=card.querySelector('img');await qr.decode();ctx.imageSmoothingEnabled=false;
 ctx.drawImage(qr,80,c.height-390,320,320);
 const a=document.createElement('a');a.href=c.toDataURL();a.download='recruitment.png';a.click();
 };
}