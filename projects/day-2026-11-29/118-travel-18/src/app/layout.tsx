import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "서천 갯벌 여행 페이지",
  description: "서천 갯벌 체험과 해양 생물을 기록하고, 회원가입과 로그인으로 나만의 여행 기록을 관리할 수 있다. 장소 이름으로 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
