import Manager from '../manager';
export default async function Page({params}:{params:Promise<{record:string}>}){return <Manager record={(await params).record}/>}
