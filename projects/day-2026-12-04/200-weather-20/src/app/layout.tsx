import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "전국 축제 날씨 정보 사이트",
  description: "여러 지역의 축제 날씨 기록을 한곳에 모으고, 축제 이름으로 날씨 기록을 검색할 수 있다. 관리자가 날씨 기록을 검수하고 회원을 관리할 수 있다. 회원가입과 로그인으로 회원을 구분",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
