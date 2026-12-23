import Manager from '../../manager';
export default async function Page({params}:{params:Promise<{record:string}>}){return <Manager enrollment record={(await params).record}/>}
